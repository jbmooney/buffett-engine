"""Two-stage 10-K reading for small caps, run through the Message Batches API (half price).

Stage 1 (triage): a fast model reads every small-cap 10-K and scores hidden value,
business quality and distress risk. Stage 2 (deep read): Opus reads the most promising
~200 in full and gives a conservative value range and a verdict.

Requires ANTHROPIC_API_KEY (or `ant auth login`). Run from GitHub Actions: see
.github/workflows/deepread.yml.
"""
from __future__ import annotations

import gzip
import json
import re
import time
from pathlib import Path

import anthropic

TRIAGE_MODEL = "claude-haiku-5-5"
DEEP_MODEL = "claude-opus-5-5"
MAX_DOC_CHARS = 320_000          # ~80k tokens: keeps Haiku under its 100k-token price tier

TRIAGE_SYSTEM = """You screen small public companies the way the young Warren Buffett did: hunting for
businesses the market has mispriced, using only what is in the annual report. You are given XBRL
headline figures and excerpts of the 10-K (business, MD&A, financial statements and notes).

Look specifically for value a ratio screen misses: cash or investments worth more than the market cap,
real estate or subsidiaries carried at old cost, overfunded pensions, tax assets, a profitable segment
hidden inside a loss-making whole, liquidations, spinoffs, tender offers, or owner-operators buying back
stock cheaply. Be equally alert to what makes a cheap stock a trap: cash burn that will consume the
assets, going-concern doubts, related-party dealings, controlling shareholders who ignore minorities,
assets in jurisdictions where shareholders cannot reach them, auditor changes, restatements.

Score conservatively. Most companies deserve low hidden-value scores."""

DEEP_SYSTEM = """You are a careful value investor doing the final read before a small-cap purchase.
Read the 10-K excerpts and figures as a skeptic. Estimate what a private buyer would pay for the whole
business today, from the assets and the earning power you can verify in the filing, and express it per
share. Give a low (bear) and base value. Count cash only after the burn needed to reach breakeven or
liquidation; haircut receivables and inventory; ignore goodwill. Say plainly when the filing does not
give enough to value the company. Filings made since the annual report (10-Q, 8-Ks, deal documents)
override it: value the company as it stands today, after any distributions, offerings, sales or
terminated deals they show, and say so in the valuation basis. Verdict 'buy' only when the base value is at least 50% above the
price AND the low value is at or above the price AND nothing in the filing suggests minority
shareholders will be prevented from receiving that value."""

TRIAGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "hidden_value_score": {"type": "integer", "description": "0-10: value the market likely misses"},
        "business_quality": {"type": "integer", "description": "0-10: durable, profitable business"},
        "distress_risk": {"type": "integer", "description": "0-10: risk of losing most of the value"},
        "category": {"type": "string", "enum": ["net_net", "hidden_assets", "quality_compounder",
                                                "special_situation", "turnaround", "cash_shell", "avoid"]},
        "thesis": {"type": "string", "description": "One sentence"},
        "red_flags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["hidden_value_score", "business_quality", "distress_risk", "category", "thesis", "red_flags"],
}

DEEP_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "value_per_share_low": {"type": "number"},
        "value_per_share_base": {"type": "number"},
        "valuation_basis": {"type": "string", "description": "How the values were built, with figures"},
        "hidden_value": {"type": "string", "description": "What the market may be missing, or 'none'"},
        "catalyst": {"type": "string", "description": "What could close the gap, or 'none'"},
        "key_risks": {"type": "array", "items": {"type": "string"}},
        "conviction": {"type": "integer", "description": "1-5"},
        "verdict": {"type": "string", "enum": ["buy", "watch", "avoid", "cannot_value"]},
    },
    "required": ["value_per_share_low", "value_per_share_base", "valuation_basis", "hidden_value",
                 "catalyst", "key_risks", "conviction", "verdict"],
}


# A note heading: "Note 7 - Debt", "7. Debt", "(7) Debt", with the title sometimes on the next line.
_NUM = r"(?im)^[ \t]*(?:note[ \t]+\(?(\d{1,2})\)?[ \t]*[.:\-\u2013\u2014]?|\(?(\d{1,2})\)?[ \t]*[.:\-\u2013\u2014)])[ \t]*\n?[ \t]*"
_KEY_WORDS = re.compile(r"debt|borrowing|credit facilit|notes payable|lease|related part|equity|stockholders|"
                        r"shareholders|warrant|preferred|contingenc|commitment|subsequent event|real estate|land|"
                        r"investment|income tax|pension|going concern|liquidity|discontinued|noncontrolling", re.I)
ANY_NOTE = re.compile(_NUM + r"([A-Z][^\n]{2,120})$")


def note_heads(fin: str) -> list[tuple[int, int, str]]:
    """(position, number, title) of each real note heading. Numbered lists and table footnotes inside a
    note ("(1) Represents borrowings ...") look the same as headings, so: when the filing writes
    "Note N", only those count; and either way the numbers must run in order (1, 2, 3 ...), which a
    footnote "(1)" in the middle of Note 9 does not."""
    ms = [(m.start(), int(m.group(1) or m.group(2)), m.group(3), m.group(1) is not None)
          for m in ANY_NOTE.finditer(fin)]
    if sum(w for *_, w in ms) >= 3:
        ms = [x for x in ms if x[3]]
    # Several numbered runs can be open at once: an index of notes, the notes themselves, and lists or
    # footnotes inside a note that count (1), (2) ... A heading extends the longest run expecting its
    # number (one missed heading may be skipped); a 1 or 2 nobody expects opens a new run. The real
    # notes are the run with the most headings, then the widest span.
    runs = []
    for pos, n, title, _ in ms:
        fits = [r for r in runs if r[-1][1] < n <= r[-1][1] + 3]
        if fits:
            max(fits, key=len).append((pos, n, title))
        elif n <= 2:
            runs.append([(pos, n, title)])
    return max(runs, key=lambda r: (len(r), r[-1][0] - r[0][0]), default=[])


def key_notes(fin: str, budget: int, per_note: int = 15_000, skip_before: int = 0) -> str:
    """The notes where traps and hidden assets live (debt, leases, related parties, equity and warrants,
    contingencies, subsequent events, real estate, investments, taxes, pensions), found by heading.
    Notes that end before skip_before are already in the text sent and are not repeated."""
    heads = note_heads(fin)
    out, used = [], 0
    for i, (pos, n, title) in enumerate(heads):
        if not _KEY_WORDS.search(title):
            continue
        end = heads[i + 1][0] if i + 1 < len(heads) else len(fin)
        if end <= skip_before:
            continue
        chunk = fin[pos:min(end, pos + per_note)]
        if used + len(chunk) > budget:
            break
        out.append(chunk)
        used += len(chunk)
    return "\n\n".join(out)


def pack_document(sections: dict[str, str], full_text: str, limit: int = MAX_DOC_CHARS,
                  biz_cap: int = 40_000, mdna_cap: int = 90_000, notes_first: bool = False) -> str:
    """Business + MD&A + financial statements and notes, trimmed to fit. With notes_first (the
    Partnership reader), the key notes are guaranteed a place before the statements fill the rest."""
    biz = sections.get("item1_business", "")[:biz_cap]
    mdna = sections.get("item7_mdna", "")[:mdna_cap]
    pos = full_text.find(mdna[:2000]) if mdna else -1
    fin = full_text[pos + len(mdna):] if pos >= 0 else full_text[-200_000:]
    room = max(limit - len(biz) - len(mdna), 50_000)
    if notes_first:
        notes = key_notes(fin, int(room * 0.6), skip_before=int(room * 0.4))
        fin_part = fin[:room - len(notes)] + ("\n\n=== KEY NOTES ===\n" + notes if notes else "")
    else:
        fin_part = fin[:room]
    parts = [("BUSINESS", biz), ("MD&A", mdna), ("FINANCIAL STATEMENTS AND NOTES", fin_part)]
    if not biz and not mdna:
        parts = [("10-K TEXT", full_text[:limit])]
    return "\n\n".join(f"=== {t} ===\n{x}" for t, x in parts if x)


def facts_block(c: dict) -> str:
    keys = ["ticker", "name", "loc", "price", "mcap", "shares", "current_assets", "cash", "liabilities",
            "ncav", "equity", "revenue", "net_income", "filed", "period"]
    return "\n".join(f"{k}: {c.get(k)}" for k in keys if c.get(k) is not None)


def request(custom_id: str, model: str, system: str, schema: dict, prompt: str, effort: str,
            max_tokens: int) -> dict:
    return {"custom_id": custom_id, "params": {
        "model": model, "max_tokens": max_tokens, "system": system,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    }}


def triage_request(c: dict, doc: str) -> dict:
    prompt = f"<figures>\n{facts_block(c)}\n</figures>\n\n<annual_report>\n{doc}\n</annual_report>"
    return request(f"t-{c['cik']}", TRIAGE_MODEL, TRIAGE_SYSTEM, TRIAGE_SCHEMA, prompt, "low", 4000)


def deep_request(c: dict, doc: str, triage: dict, recent: str = "") -> dict:
    prompt = (f"<figures>\n{facts_block(c)}\n</figures>\n\n<first_read>\n{json.dumps(triage)}\n</first_read>\n\n"
              f"<annual_report>\n{doc}\n</annual_report>")
    if recent:
        prompt += f"\n\n<since_the_annual_report>\n{recent}\n</since_the_annual_report>"
    return request(f"d-{c['cik']}", DEEP_MODEL, DEEP_SYSTEM, DEEP_SCHEMA, prompt, "high", 32000)


def run_batch(client: anthropic.Anthropic, requests: list[dict], poll: int = 60) -> tuple[dict, dict]:
    """Submit, wait, and return ({custom_id: parsed json}, usage totals). Refusals and errors are skipped."""
    chunks, cur, size = [], [], 0
    for r in requests:  # a batch may be at most 256 MB; keep each well under it
        n = len(json.dumps(r).encode())
        if cur and size + n > 150_000_000:
            chunks.append(cur)
            cur, size = [], 0
        cur.append(r)
        size += n
    if cur:
        chunks.append(cur)
    ids = []
    for chunk in chunks:  # submit all, then wait
        batch = client.messages.batches.create(requests=chunk)
        print(f"batch {batch.id}: {len(chunk)} requests", flush=True)
        ids.append(batch.id)
    for bid in ids:
        while client.messages.batches.retrieve(bid).processing_status != "ended":
            time.sleep(poll)
    return collect(client, ids)


def recent_batches(client: anthropic.Anthropic, prefix: str, max_age_hours: float = 48) -> list[str]:
    """IDs of recently ended batches whose requests start with `prefix` (re-read results without paying again)."""
    out, cutoff = [], time.time() - max_age_hours * 3600
    for b in client.messages.batches.list(limit=50):
        if b.processing_status != "ended" or b.created_at.timestamp() < cutoff:
            continue
        first = next(iter(client.messages.batches.results(b.id)), None)
        if first is not None and first.custom_id.startswith(prefix):
            out.append(b.id)
    return out


ARCHIVE = Path(__file__).resolve().parent.parent / "results" / "llm_archive"


def archive(client: anthropic.Anthropic, bid: str) -> Path:
    """Keep every answer of a batch (custom_id, model, raw text) in git: batch results expire after 29 days."""
    path = ARCHIVE / f"{bid}.jsonl.gz"
    if not path.exists():
        ARCHIVE.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")  # renamed only when complete, so a failed download is retried
        with gzip.open(tmp, "wt") as f:
            for r in client.messages.batches.results(bid):
                row = {"custom_id": r.custom_id, "status": r.result.type}
                if r.result.type == "succeeded":
                    m = r.result.message
                    row |= {"model": m.model, "stop_reason": m.stop_reason,
                            "text": next((b.text for b in m.content if b.type == "text"), "")}
                f.write(json.dumps(row) + "\n")
        tmp.rename(path)
    return path


def collect(client: anthropic.Anthropic, batch_ids: list[str]) -> tuple[dict, dict]:
    results, usage = {}, {"input_tokens": 0, "output_tokens": 0, "failed": 0}
    for bid in batch_ids:
        archive(client, bid)
        for r in client.messages.batches.results(bid):
            if r.result.type != "succeeded":
                usage["failed"] += 1
                continue
            msg = r.result.message
            usage["input_tokens"] += msg.usage.input_tokens
            usage["output_tokens"] += msg.usage.output_tokens
            if msg.stop_reason != "end_turn":  # refusal or max_tokens
                usage["failed"] += 1
                continue
            text = next((blk.text for blk in msg.content if blk.type == "text"), "")
            try:
                results[r.custom_id] = json.loads(text)
            except json.JSONDecodeError:
                usage["failed"] += 1
    return results, usage


def triage_rank(t: dict) -> float:
    return t["hidden_value_score"] + 0.5 * t["business_quality"] - 0.8 * t["distress_risk"] \
        - (5 if t["category"] in ("avoid", "cash_shell") else 0)
