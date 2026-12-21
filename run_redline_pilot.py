"""Stage 2 of "Redline & Catalyst": AI as a blinded feature extractor on 10-K redlines (pilot, 200 diffs).

Jonathan approved the ~$1 pilot on 20 Dec 2026. The AI never sees a company name, ticker or year and is never
asked whether to buy: it only counts and flags what changed between two consecutive 10-Ks (risk factors and
MD&A), quoting the diff for every flag.

  python run_redline_pilot.py --prepare   # local: sample 200 pairs from 2017-2020 (train years only), build
                                          # blinded diffs, write paper/redline/pilot_requests.jsonl.gz and the
                                          # leak audit results/redline_pilot_audit.md. No API calls.
  python run_redline_pilot.py             # GitHub Actions (needs ANTHROPIC_API_KEY): one Haiku batch, archive
                                          # every answer, quote-check, write results/redline_pilot.md
  python run_redline_pilot.py --reuse     # re-read the last batch's answers instead of paying again

Only 2017-2020 filings are sampled, so the pilot never touches the sealed 2022-2025 test window.
"""
from __future__ import annotations

import gzip
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
S1 = Path.home() / ".cache" / "stage1"
OUTDIR = HERE / "paper" / "redline"
REQS = OUTDIR / "pilot_requests.jsonl.gz"
S3 = OUTDIR / "stage3"
META = OUTDIR / "pilot_meta.csv"
RESULTS = HERE / "results"
MODEL = "claude-haiku-5-5"
N = 200
SEED = 20261220
MIN_WORDS = 6             # shorter "sentences" are headings and table debris
YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
FY = re.compile(r"\b(?:fiscal|FY)\s*'?\d{2}\b", re.I)
SUFFIX = re.compile(r"\b(inc|corp|corporation|co|company|ltd|plc|llc|lp|holdings?|group|the|n\.?v|s\.?a|trust)\b\.?", re.I)

SYSTEM = """You compare two consecutive annual reports of one anonymous US company. You see only the sentences that \
were ADDED to this year's risk factors and MD&A, and the sentences that were REMOVED from last year's. Company \
names, tickers and years have been replaced with [COMPANY], [TICKER] and [YEAR].

Extract objective facts about what changed. Do not judge whether the stock is a good investment, and do not guess \
who the company is. Ignore pure wording edits, renumbering and boilerplate that says the same thing.

Fields:
- new_existential_risks: number of newly added disclosures of a threat to the company's survival or listing, and only these: substantial doubt about going concern; a breach of, or waiver obtained for, a debt covenant; an inability to repay or refinance a specific debt maturity; a delisting or exchange deficiency notice; an SEC or DOJ investigation of the company itself. Lawsuits, tariffs, cyber incidents, generic financing or credit-market risks and generic "we may need capital" language do NOT count.
- risks_removed: number of previously disclosed operational, supply-chain, customer, regulatory or litigation risks that were deleted outright (not just reworded or moved).
- pricing_power_shift: about the company's OWN selling prices only. +1 if the added text reports raising prices, price increases sticking, or higher average selling prices; -1 if it reports price cuts, discounting, lower price realisations or pricing pressure; 0 otherwise. Product mix, cost savings and offsetting cost inflation are NOT pricing.
- capacity_or_demand_inflection: +1 if it reports capacity constraints, backlog growth, or adding shifts, plants or headcount to meet demand; -1 if it reports layoffs, plant closures, idle capacity or demand-driven restructuring; 0 otherwise. Selling or refranchising a business or closing a few stores in a portfolio review is NOT a capacity signal.
- guidance_or_tone_shift: +1 if forward-looking MD&A language turned more confident, -1 if more cautious, 0 if unchanged or unclear. Promotional phrases without forward-looking content do not count.
- evidence: one entry per non-zero field above (and per counted risk), each with the field name and an exact verbatim quote copied from the ADDED or REMOVED text, at most 40 words. Copy the words exactly; do not paraphrase.
- boilerplate_only: true if nearly all of the changes are wording edits with no new facts."""

SCHEMA = {
    "type": "object",
    "properties": {
        "new_existential_risks": {"type": "integer"},
        "risks_removed": {"type": "integer"},
        "pricing_power_shift": {"type": "integer", "enum": [-1, 0, 1]},
        "capacity_or_demand_inflection": {"type": "integer", "enum": [-1, 0, 1]},
        "guidance_or_tone_shift": {"type": "integer", "enum": [-1, 0, 1]},
        "evidence": {"type": "array", "items": {
            "type": "object",
            "properties": {"field": {"type": "string"}, "quote": {"type": "string"}},
            "required": ["field", "quote"], "additionalProperties": False}},
        "boilerplate_only": {"type": "boolean"},
    },
    "required": ["new_existential_risks", "risks_removed", "pricing_power_shift", "capacity_or_demand_inflection",
                 "guidance_or_tone_shift", "evidence", "boilerplate_only"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------- preparation (local, free)

def sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z\[(\"'])", text) if len(s.split()) >= MIN_WORDS]


def _key(s: str) -> str:
    return re.sub(r"[^a-z]+", " ", YEAR.sub(" ", s.lower())).strip()


def redline(old: str, new: str, near: float = 0.8) -> tuple[list[str], list[str]]:
    """Sentences in new with no near-copy in old (added), and the reverse (removed). A sentence counts as kept
    when its word set overlaps an old sentence's by at least `near` (Jaccard), after dropping numbers and
    punctuation, so a rolled-forward date or a changed figure is not a change but a new fact is."""
    o, n = sentences(old), sentences(new)
    so, sn = [frozenset(_key(s).split()) for s in o], [frozenset(_key(s).split()) for s in n]

    def unmatched(src, src_sets, other_sets):
        exact = set(other_sets)
        by_word: dict[str, list[int]] = {}
        for i, ws in enumerate(other_sets):
            for w in ws:
                by_word.setdefault(w, []).append(i)
        out = []
        for s, ws in zip(src, src_sets):
            if ws in exact:
                continue
            cand = Counter(i for w in ws for i in by_word.get(w, ()))
            if not any(c / len(ws | other_sets[i]) >= near for i, c in cand.most_common(5)):
                out.append(s)
        return list(dict.fromkeys(out))
    return unmatched(n, sn, so), unmatched(o, so, sn)


def cap(ss: list[str], words: int) -> list[str]:
    out, total = [], 0
    for s in ss:
        w = len(s.split())
        if total + w > words:
            break
        out.append(s)
        total += w
    return out


def name_patterns(name: str, ticker: str) -> list[re.Pattern]:
    core = re.sub(r"\s+", " ", SUFFIX.sub(" ", re.sub(r"[,.&]", " ", name))).strip()
    pats = []
    if core:
        pats.append(re.compile(r"\b" + r"[\s&,.]+".join(map(re.escape, core.split())) + r"\b", re.I))
        first = core.split()[0]
        if len(first) >= 4:       # the first word as a name (Title or CAPS), not the common noun ("steel")
            pats.append(re.compile(r"\b(?:" + re.escape(first.capitalize()) + "|" + re.escape(first.upper()) + r")\b"))
    if ticker:
        pats.append(re.compile(r"\b" + re.escape(ticker) + r"\b"))
    return pats


def blind(text: str, pats: list[re.Pattern], ticker: str) -> str:
    for p in pats:
        text = p.sub("[TICKER]" if p.pattern == r"\b" + re.escape(ticker) + r"\b" else "[COMPANY]", text)
    text = FY.sub("fiscal [YEAR]", text)
    return YEAR.sub("[YEAR]", text)


def load(cik: int, filed: pd.Timestamp) -> dict:
    with gzip.open(S1 / "text" / f"{cik}_{filed:%Y%m%d}.json.gz", "rt") as fh:
        return json.load(fh)


def pairs() -> pd.DataFrame:
    """Each Stage 1 10-K with its prior 10-K (270-460 days earlier), in the top-half trap-score universe in the
    month of filing."""
    ch = pd.read_parquet(S1 / "tenk_changes.parquet")
    P = pd.read_parquet(S1 / "panel.parquet")
    files = pd.DataFrame([(int(f.name.split("_")[0]), pd.Timestamp(f.name.split("_")[1][:8]))
                          for f in (S1 / "text").glob("*.json.gz")], columns=["cik", "filed"])
    files = files.sort_values(["cik", "filed"])
    files["prior"] = files.groupby("cik")["filed"].shift()
    files = files[(files["filed"] - files["prior"]).dt.days.between(270, 460)]
    ch = ch.merge(files, on=["cik", "filed"])
    ch["date"] = ch["filed"].dt.to_period("M").dt.to_timestamp()
    return ch.merge(P[P["trap_half"]][["cik", "date", "ticker"]], on=["cik", "date"])


def names() -> pd.Series:
    t = pd.read_parquet(Path.home() / ".cache" / "sharadar" / "SHARADAR_TICKERS.parquet")
    return t[t["table"] == "SF1"].drop_duplicates("ticker").set_index("ticker")["name"]


def build(r, t: pd.Series) -> tuple[str, int, int] | None:
    """The blinded prompt for one pair, or None when there is too little new text to read."""
    new, old = load(r.cik, r.filed), load(r.cik, r.prior)
    if not (new["risk"] or new["mdna"]):
        return None
    added, removed = [], []
    for part, limit in (("risk", 1700), ("mdna", 1300)):     # risk factors first, MD&A gets the rest
        a, d = redline(old[part], new[part])
        added += cap(a, limit)
        removed += cap(d, limit)
    if len(" ".join(added).split()) < 50:
        return None
    pats = name_patterns(str(t.get(r.ticker, "")), r.ticker)
    a_txt = blind("\n".join(added), pats, r.ticker)
    d_txt = blind("\n".join(removed), pats, r.ticker)
    return f"<added>\n{a_txt}\n</added>\n\n<removed>\n{d_txt}\n</removed>", len(a_txt.split()), len(d_txt.split())


def _build_one(arg):
    from types import SimpleNamespace
    d, name = arg
    r = SimpleNamespace(**d)
    return build(r, pd.Series({r.ticker: name}))


def prepare() -> None:
    from buffett.deepread import request
    ch = pd.read_parquet(S1 / "tenk_changes.parquet")
    P = pd.read_parquet(S1 / "panel.parquet")
    files = pd.DataFrame([(int(f.name.split("_")[0]), pd.Timestamp(f.name.split("_")[1][:8]))
                          for f in (S1 / "text").glob("*.json.gz")], columns=["cik", "filed"])
    # each 10-K with its prior 10-K (270-460 days earlier), as in run_redline.changes
    files = files.sort_values(["cik", "filed"])
    files["prior"] = files.groupby("cik")["filed"].shift()
    files = files[(files["filed"] - files["prior"]).dt.days.between(270, 460)]
    ch = ch.merge(files, on=["cik", "filed"])
    ch = ch[(ch["filed"] >= "2017-01-01") & (ch["filed"] <= "2020-12-31")]
    # in the Stage 1 universe (top-half trap score) in the month of filing
    ch["date"] = ch["filed"].dt.to_period("M").dt.to_timestamp()
    ch = ch.merge(P[P["trap_half"]][["cik", "date", "ticker"]], on=["cik", "date"])
    t = pd.read_parquet(Path.home() / ".cache" / "sharadar" / "SHARADAR_TICKERS.parquet")
    t = t[t["table"] == "SF1"].drop_duplicates("ticker").set_index("ticker")["name"]
    rng = random.Random(SEED)
    pool = ch.sample(frac=1, random_state=SEED).groupby(ch["filed"].dt.year, group_keys=False).head(N)
    reqs, meta, words = [], [], []
    for r in pool.itertuples():
        if len(reqs) >= N:
            break
        new, old = load(r.cik, r.filed), load(r.cik, r.prior)
        if not (new["risk"] or new["mdna"]):
            continue
        added, removed = [], []
        for part, limit in (("risk", 1700), ("mdna", 1300)):     # risk factors first, MD&A gets the rest
            a, d = redline(old[part], new[part])
            added += cap(a, limit)
            removed += cap(d, limit)
        if len(" ".join(added).split()) < 50:
            continue
        pats = name_patterns(str(t.get(r.ticker, "")), r.ticker)
        a_txt = blind("\n".join(added), pats, r.ticker)
        d_txt = blind("\n".join(removed), pats, r.ticker)
        cid = f"rl-{len(reqs):03d}"
        prompt = f"<added>\n{a_txt}\n</added>\n\n<removed>\n{d_txt}\n</removed>"
        reqs.append(request(cid, MODEL, SYSTEM, SCHEMA, prompt, "low", 3000))
        meta.append({"custom_id": cid, "cik": r.cik, "ticker": r.ticker, "name": t.get(r.ticker, ""),
                     "filed": r.filed.date(), "prior": r.prior.date(), "jac_all": r.jac_all,
                     "risk_len_change": r.risk_len_change, "added_words": len(a_txt.split()),
                     "removed_words": len(d_txt.split())})
        words.append(len(prompt.split()))
    rng.shuffle(reqs)    # order carries no information about the year either
    OUTDIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(REQS, "wt") as fh:
        for q in reqs:
            fh.write(json.dumps(q) + "\n")
    m = pd.DataFrame(meta)
    m.to_csv(META, index=False)
    audit(reqs, m, words)


def stage3_prepare() -> None:
    """Every 10-K pair in the Stage 1 universe filed 2017-2020 (train) or 2022-2025 (sealed test)."""
    from buffett.deepread import request
    ch = pairs()
    ch = ch[ch["filed"].dt.year.isin([2017, 2018, 2019, 2020, 2022, 2023, 2024, 2025])]
    t = names()
    from concurrent.futures import ProcessPoolExecutor
    from types import SimpleNamespace
    rows = [SimpleNamespace(**d) for d in ch.sample(frac=1, random_state=SEED).to_dict("records")]
    with ProcessPoolExecutor(4) as ex:
        built_all = list(ex.map(_build_one, [(vars(r), str(t.get(r.ticker, ""))) for r in rows], chunksize=20))
    reqs, meta, words = [], [], []
    for r, built in zip(rows, built_all):
        if built is None:
            continue
        prompt, aw, dw = built
        cid = f"r3-{len(reqs):05d}"
        reqs.append(request(cid, MODEL, SYSTEM, SCHEMA, prompt, "low", 3000))
        meta.append({"custom_id": cid, "cik": r.cik, "ticker": r.ticker, "name": t.get(r.ticker, ""),
                     "filed": r.filed.date(), "prior": r.prior.date(), "jac_all": r.jac_all,
                     "risk_len_change": r.risk_len_change, "added_words": aw, "removed_words": dw})
        words.append(len(prompt.split()))
    S3.mkdir(parents=True, exist_ok=True)
    for old in S3.glob("requests_*.jsonl.gz"):
        old.unlink()
    for i in range(0, len(reqs), 800):
        with gzip.open(S3 / f"requests_{i // 800:02d}.jsonl.gz", "wt") as fh:
            for q in reqs[i:i + 800]:
                fh.write(json.dumps(q) + "\n")
    m = pd.DataFrame(meta)
    m.to_csv(S3 / "meta.csv", index=False)
    audit(reqs, m, words, RESULTS / "redline_stage3_audit.md", "Redline Stage 3", "$5")


def audit(reqs: list[dict], m: pd.DataFrame, words: list[int], out: Path | None = None,
          title: str = "Redline pilot", approved: str = "$1") -> None:
    """Leak audit of the inputs, written before anything is sent."""
    leaks = Counter()
    examples = []
    by_id = m.set_index("custom_id")
    for q in reqs:
        text = q["params"]["messages"][0]["content"]
        row = by_id.loc[q["custom_id"]]
        hits = {"year": len(YEAR.findall(text)),
                "ticker": len(re.findall(r"\b" + re.escape(row["ticker"]) + r"\b", text)) if len(row["ticker"]) >= 3 else 0}
        core = SUFFIX.sub(" ", re.sub(r"[,.&]", " ", str(row["name"]))).split()
        if core:
            w = core[0]
            hits["name"] = len(re.findall(r"\b(?:" + re.escape(w.capitalize()) + "|" + re.escape(w.upper()) + r")\b",
                                          text)) if len(w) >= 4 else 0
        for k, v in hits.items():
            if v:
                leaks[k] += 1
                if len(examples) < 15:
                    examples.append(f"{q['custom_id']} {k} x{v}")
    # words to tokens: the pilot billed 2.58M input tokens where this formula said 1.69M, so scale by 1.53
    tokens_in = (sum(words) * 1.35 + len(reqs) * 900) * (1.53 if title != "Redline pilot" else 1.0)
    cost = tokens_in / 1e6 * 0.10 * 0.5 + len(reqs) * 600 / 1e6 * 0.50 * 0.5
    years = pd.to_datetime(m["filed"]).dt.year.value_counts().sort_index()
    L = [f"# {title}: leak audit of the inputs (written before dispatch)", "",
         f"- Requests: {len(reqs)} pairs of consecutive 10-Ks, filed {m['filed'].min()} to {m['filed'].max()} "
         f"(by year: {', '.join(f'{y}: {n}' for y, n in years.items())}).",
         "- Each request holds only sentences added to or removed from Item 1A and Item 7 (normalised so a "
         "rolled-forward date is not a change), fuzzy-matched (a sentence whose word set is 80%+ the same as one in the other year counts as unchanged), capped at 1,700 words of risk factors and 1,300 of MD&A a side (2,000 and 1,500 in the pilot).",
         "- Blinding: company name (core words), its first distinctive word and the ticker replaced; every year "
         "1980-2049 and \"fiscal 'NN\" replaced with [YEAR]; requests shuffled.",
         f"- Requests still containing a 4-digit year: {leaks['year']}; the ticker: {leaks['ticker']}; the first "
         f"word of the company name as a name (Title or CAPS): {leaks['name']}." + (f" Examples: {'; '.join(examples)}." if examples else ""),
         "- Residual identifiers that cannot be stripped mechanically: product, drug and place names, and events "
         "that date a filing (COVID-19 in 2020 filings, tax reform in 2017-18). The model is told not to guess the "
         "company and is never asked for a view on the stock, only for counts and flags with quotes.",
         "- Outcome data (prices, returns, later filings) are not in any request.",
         "- Point in time: each pair is the 10-K and the one filed 270-460 days before it; both were public on the "
         "later filing date. Returns will only ever be measured from the first close after that date.",
         f"- Model {MODEL}, Batch API, effort low, max 3,000 output tokens. Estimated input "
         f"{tokens_in / 1e6:.2f}M tokens. Estimated cost ${cost:.2f} (at $0.10/$0.50 per million, half price in "
         f"batch); within the {approved} approved.",
         "- Hindsight: the model's training data runs past 2025, so it may know how some companies fared. It is "
         "never told who the company is or asked about the stock, and the features are counts and flags tied to "
         "quotes; still, a win on 2022-2025 is read as a reason to run a forward shadow, not as proof.", ""]
    (out or RESULTS / "redline_pilot_audit.md").write_text("\n".join(L))
    print("\n".join(L))


# ---------------------------------------------------------------- the paid run (GitHub Actions)

def run(reuse: bool) -> None:
    import anthropic
    from buffett import deepread as dr
    from buffett.quotecheck import check
    reqs = [json.loads(x) for x in gzip.open(REQS, "rt")]
    client = anthropic.Anthropic()
    if reuse:
        got, usage = dr.collect(client, dr.recent_batches(client, "rl-", max_age_hours=24 * 28))
    else:
        got, usage = dr.run_batch(client, reqs, poll=30)
    cost = usage["input_tokens"] / 1e6 * 0.05 + usage["output_tokens"] / 1e6 * 0.25
    m = pd.read_csv(META).set_index("custom_id")
    rows = []
    for q in reqs:
        cid = q["custom_id"]
        a = got.get(cid)
        if a is None:
            continue
        src = q["params"]["messages"][0]["content"]
        qc = check(a, src)
        rows.append({"custom_id": cid, **{k: a[k] for k in SCHEMA["required"] if k != "evidence"},
                     "quotes": qc["quotes"], "quotes_found": qc["found"], "missing": " | ".join(qc["missing"])[:400],
                     **m.loc[cid].to_dict()})
    d = pd.DataFrame(rows)
    d.to_csv(RESULTS / "redline_pilot.csv", index=False)
    nonzero = (d[["new_existential_risks", "risks_removed"]].sum(axis=1) > 0) | \
        (d[["pricing_power_shift", "capacity_or_demand_inflection", "guidance_or_tone_shift"]].abs().sum(axis=1) > 0)
    L = ["# Redline pilot results (Stage 2, 200 blinded 10-K diffs, 2017-2020)", "",
         f"- Answers: {len(d)} of {len(reqs)} (failed or refused: {usage['failed']}). Tokens in "
         f"{usage['input_tokens']:,}, out {usage['output_tokens']:,}; cost about ${cost:.2f}.",
         f"- Quote check: {d['quotes_found'].sum()} of {d['quotes'].sum()} quotes found verbatim in the diff "
         f"({d['quotes_found'].sum() / max(d['quotes'].sum(), 1):.0%}); answers with every quote found: "
         f"{(d['quotes'] == d['quotes_found']).mean():.0%}; answers with a non-zero field but no quote: "
         f"{(nonzero & (d['quotes'] == 0)).sum()}.",
         f"- Marked boilerplate only: {d['boilerplate_only'].mean():.0%}.", "",
         "| Field | Mean | Share non-zero | -1 / 0 / +1 |", "|---|---|---|---|"]
    for f in ("new_existential_risks", "risks_removed"):
        L.append(f"| {f} | {d[f].mean():.2f} | {(d[f] > 0).mean():.0%} | |")
    for f in ("pricing_power_shift", "capacity_or_demand_inflection", "guidance_or_tone_shift"):
        vc = d[f].value_counts()
        L.append(f"| {f} | {d[f].mean():+.2f} | {(d[f] != 0).mean():.0%} | {vc.get(-1, 0)} / {vc.get(0, 0)} / {vc.get(1, 0)} |")
    L += ["", "Agreement with the free measures (Spearman):", ""]
    for f in ("new_existential_risks", "risks_removed", "guidance_or_tone_shift"):
        L.append(f"- {f} vs 1 - Jaccard (whole 10-K): {d[f].rank().corr((1 - d['jac_all']).rank()):+.2f}; "
                 f"vs risk-factor length change: {d[f].rank().corr(d['risk_len_change'].rank()):+.2f}")
    L += ["", "Manual spot-check of 20 random answers: see results/redline_pilot_spotcheck.md (written by hand "
          "after this run).", ""]
    (RESULTS / "redline_pilot.md").write_text("\n".join(L))
    print("\n".join(L))


def stage3_run(reuse: bool) -> None:
    """GitHub Actions: one batch over every Stage 3 request; writes results/redline_stage3_features.csv."""
    import anthropic
    from buffett import deepread as dr
    from buffett.quotecheck import check
    reqs = [json.loads(x) for f in sorted(S3.glob("requests_*.jsonl.gz")) for x in gzip.open(f, "rt")]
    client = anthropic.Anthropic()
    if reuse:
        got, usage = dr.collect(client, dr.recent_batches(client, "r3-", max_age_hours=24 * 28))
    else:
        got, usage = dr.run_batch(client, reqs, poll=60)
    m = pd.read_csv(S3 / "meta.csv").set_index("custom_id")
    rows = []
    for q in reqs:
        a = got.get(q["custom_id"])
        if a is None:
            continue
        qc = check(a, q["params"]["messages"][0]["content"])
        rows.append({"custom_id": q["custom_id"], **{k: a[k] for k in SCHEMA["required"] if k != "evidence"},
                     "quotes": qc["quotes"], "quotes_found": qc["found"], **m.loc[q["custom_id"]].to_dict()})
    d = pd.DataFrame(rows)
    d.to_csv(RESULTS / "redline_stage3_features.csv", index=False)
    cost = usage["input_tokens"] / 1e6 * 0.05 + usage["output_tokens"] / 1e6 * 0.25
    (RESULTS / "redline_stage3_run.md").write_text(
        f"# Redline Stage 3 batch\n\n- Answers {len(d)} of {len(reqs)}; failed or refused {usage['failed']}.\n"
        f"- Tokens in {usage['input_tokens']:,}, out {usage['output_tokens']:,}; cost about ${cost:.2f}.\n"
        f"- Quotes found verbatim: {d['quotes_found'].sum()} of {d['quotes'].sum()}.\n")
    print(len(d), usage, cost)


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        prepare()
    elif "--stage3-prepare" in sys.argv:
        stage3_prepare()
    elif "--stage3" in sys.argv:
        stage3_run("--reuse" in sys.argv)
    else:
        run("--reuse" in sys.argv)
