"""AI filing reader, $1 trial (Jonathan approved 24 Dec 2026: "Yes, after a $1 trial").

Goal: every filing of every stock in the universe read in full before any decision. Insider and ownership
forms are read free by buffett/ownership.py. This reads the text filings (10-K, 10-Q, 8-K with every
exhibit, proxies, prospectuses, registration statements, everything else) with Haiku, every word: a long
filing is cut into parts of at most ~85k tokens (Haiku 5.5's lower price tier ends at 100k) and every part is
read. Nothing is truncated.

The trial reads 75 stocks: the fund's four holdings (all 58 text filings since their annual reports, so the
answers can be checked against what was found by hand on 24 Dec), every shadow-sleeve holding, and random
universe stocks to make 100, each with its text filings of the last 60 days.

  python run_filing_reader.py --prepare   # local: fetch filings from EDGAR, write the requests and a cost
                                          # estimate (results/filing_reader_plan.md). No API calls.
  python run_filing_reader.py             # GitHub Actions: one Haiku batch; refuses if the estimate > $1.50
  python run_filing_reader.py --reuse     # re-read the last batch's answers instead of paying again

Accuracy is judged three ways in results/filing_reader_trial.md: quotes found verbatim in the filing; recall
of the facts found by hand for the four holdings; and a hand check of 20 random answers (done in session).
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "paper" / "reader"
REQS = OUT / "trial_requests.jsonl.gz"
META = OUT / "trial_meta.csv"
RESULTS = HERE / "results"
MODEL = "claude-haiku-5-5"
PART_CHARS = 300_000          # about 75-85k tokens, under Haiku 5.5's 100k-token price step
MAX_COST = 1.10
SEED = 20261224
N_STOCKS = 75             # trimmed from 100 so the trial stays about $1 (100 stocks estimated $1.29)
HOLDINGS = {"SAFE": "2026-02-11", "EGAN": "2026-09-09", "FRPH": "2026-04-14", "BL": "2026-02-25"}

SYSTEM = """You read one SEC filing (or one part of a long filing) for an investor who must not miss anything \
that could change what the company is worth or whether its story still holds. Read every word, including \
exhibits, footnotes and tables.

Report only what this text says. Do not use outside knowledge, do not guess, and do not give investment advice.

Fields:
- summary: what this filing (part) is and says, at most 60 words.
- facts: every fact an owner of the stock would want to know, each with a category and an exact verbatim \
quote (at most 40 words, copied exactly). Categories: results (revenue, profit, cash flow, occupancy and \
other operating figures), guidance (outlook, forecasts, targets, changes to them), capital (debt raised or \
repaid, maturities, covenants, share issues, dilution, buybacks, dividends), ownership (large holders, \
activists, insider trades, resale registrations), management (departures, appointments, pay, related-party \
deals), deal (mergers, tender offers, asset sales, spin-offs, joint ventures, strategic reviews), legal \
(lawsuits, investigations, regulatory actions), red_flag (going concern doubt, restatement, auditor change, \
material weakness, late filing, delisting notice, covenant breach or waiver, impairment), other. \
Leave out boilerplate that says nothing specific about this company.
- value_relevance: "material" if a fact here could change a careful estimate of the company's value or \
its risk; "minor" if it adds small detail; "none" if routine (an address change, a standard consent).
- direction: -1 if the material facts are bad for owners, +1 if good, 0 if mixed or none."""

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "facts": {"type": "array", "items": {"type": "object", "properties": {
            "category": {"type": "string", "enum": ["results", "guidance", "capital", "ownership", "management",
                                                    "deal", "legal", "red_flag", "other"]},
            "fact": {"type": "string"}, "quote": {"type": "string"}},
            "required": ["category", "fact", "quote"], "additionalProperties": False}},
        "value_relevance": {"type": "string", "enum": ["material", "minor", "none"]},
        "direction": {"type": "integer", "enum": [-1, 0, 1]},
    },
    "required": ["summary", "facts", "value_relevance", "direction"],
    "additionalProperties": False,
}

# Facts found by hand on 24 Dec 2026 in the four holdings' filings: the trial measures how many the AI finds.
KNOWN = [
    ("SAFE", "0001104659-26-034546", "MSD may resell up to 6,105,389 shares"),
    ("SAFE", "0001104659-26-034555", "GIC may resell up to 4,248,435 shares"),
    ("SAFE", "0001104659-26-073173", "Brookfield buys 49% of a ground-lease portfolio at about $348M"),
    ("SAFE", "0001104659-26-074611", "$225M notes due 2056, cash coupon 4.00% stepping up to 6.615%"),
    ("SAFE", "0001104659-26-113313", "Star Holdings loan maturity extended to March 2029"),
    ("SAFE", "0001104659-26-062569", "3,000,000 more shares for the incentive plan"),
    ("EGAN", "0001066194-26-000017", "quarterly revenue fell (about $21.9M vs $23.5M)"),
    ("EGAN", "0001066194-26-000023", "options to executives at $5.96"),
    ("FRPH", "0000844059-26-000071", "auditor changed from Baker Tilly to Forvis Mazars"),
    ("FRPH", "0000844059-26-000058", "industrial occupancy fell to 69.9% ex-Chelsea"),
    ("BL", "0001193125-26-100451", "cooperation agreement with Engaged Capital, two new directors"),
    ("BL", "0001628280-26-018395", "buyback raised to $500M"),
    ("BL", "0001628280-26-052541", "buyback raised to $600M"),
    ("BL", "0001628280-26-051856", "founder Therese Tucker retired, consulting agreement"),
    ("BL", "0001171843-26-007177", "outlook lowered on the timing of customer decisions"),
]


def text_filings(cik: int, since, asof) -> pd.DataFrame:
    from buffett import freshness, reads
    df = freshness.filings(cik)
    if df is None:
        return pd.DataFrame()
    df = df[(df["filed"] > pd.Timestamp(since)) & (df["filed"] <= pd.Timestamp(asof))]
    return df[~df["form"].map(reads.is_structured)]


def parts(text: str) -> list[str]:
    return [text[i:i + PART_CHARS] for i in range(0, len(text), PART_CHARS)] or [""]


def prepare() -> None:
    sys.path.insert(0, str(HERE))
    from buffett import deepread as dr, freshness
    from run_fund import cik_of
    asof = pd.Timestamp("2026-12-24")
    picks = {s: (cik_of(s), d) for s, d in HOLDINGS.items()}
    for f in sorted((HERE / "paper" / "shadows").glob("*/*.json")):
        for p in json.load(open(f))["picks"]:
            picks.setdefault(p["ticker"], (int(p["cik"]), asof - pd.Timedelta(days=60)))
    uni = pd.read_csv(HERE / "paper" / "shadows" / "universe.csv").drop_duplicates("ticker")
    rng = random.Random(SEED)
    pool = [r for r in uni.itertuples() if r.ticker not in picks]
    rng.shuffle(pool)
    for r in pool:
        if len(picks) >= N_STOCKS:
            break
        picks[r.ticker] = (int(r.cik), asof - pd.Timedelta(days=60))
    reqs, meta = [], []
    for sym, (cik, since) in picks.items():
        for f in text_filings(cik, since, asof).itertuples():
            text = freshness.filing_text(cik, f.accession, every=True)
            ps = parts(text)
            for i, p in enumerate(ps):
                cid = f"fr-{len(reqs):05d}"
                head = (f"Company: {sym}. Filing: {f.form} filed {f.filed:%Y-%m-%d}, accession {f.accession}"
                        + (f", part {i + 1} of {len(ps)}" if len(ps) > 1 else "") + ".")
                reqs.append(dr.request(cid, MODEL, SYSTEM, SCHEMA, f"{head}\n\n<filing>\n{p}\n</filing>", "low", 8000))
                meta.append({"custom_id": cid, "symbol": sym, "cik": cik, "accession": f.accession, "form": f.form,
                             "filed": f"{f.filed:%Y-%m-%d}", "part": i + 1, "parts": len(ps), "chars": len(p),
                             "holding": sym in HOLDINGS})
    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.open(REQS, "wt") as fh:
        for q in reqs:
            fh.write(json.dumps(q) + "\n")
    m = pd.DataFrame(meta)
    m.to_csv(META, index=False)
    tok_in = m["chars"].sum() / 3.6 + len(m) * 900
    cost = tok_in / 1e6 * 0.10 * 0.5 + len(m) * 1500 / 1e6 * 0.50 * 0.5
    per_filing = cost / max(m["accession"].nunique(), 1)
    L = ["# AI filing reader: trial plan (no API calls yet)", "",
         f"- Stocks: {m['symbol'].nunique()} with text filings, of {N_STOCKS} chosen ({sum(m.groupby('symbol').ngroups for _ in [0])} "
         f"read; the rest had only insider/ownership forms, which the free parser reads).",
         f"- Text filings: {m['accession'].nunique()}, sent as {len(m)} parts (longest filing "
         f"{m.groupby('accession')['chars'].sum().max():,} characters). Nothing truncated.",
         f"- Forms: {', '.join(f'{k} {v}' for k, v in m.drop_duplicates('accession')['form'].value_counts().items())}.",
         f"- Estimated input {tok_in / 1e6:.2f}M tokens; estimated cost ${cost:.2f} with {MODEL} on the Batch API "
         f"(${per_filing:.4f} per filing). The run refuses if the estimate is above ${MAX_COST:.2f}.",
         f"- No backtest, so no look-ahead risk: these are live filings up to 24 Dec 2026."]
    (RESULTS / "filing_reader_plan.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def run(reuse: bool) -> None:
    import anthropic
    sys.path.insert(0, str(HERE))
    from buffett import deepread as dr, quotecheck
    with gzip.open(REQS, "rt") as fh:
        reqs = [json.loads(x) for x in fh]
    m = pd.read_csv(META)
    est = (m["chars"].sum() / 3.6 + len(m) * 900) / 1e6 * 0.05 + len(m) * 1500 / 1e6 * 0.25
    if est > MAX_COST:
        sys.exit(f"estimated ${est:.2f} is above the approved ${MAX_COST:.2f}; not running")
    client = anthropic.Anthropic()
    if reuse:
        got, usage = dr.collect(client, dr.recent_batches(client, "fr-", max_age_hours=24 * 28))
    else:
        got, usage = dr.run_batch(client, reqs, poll=30)
    cost = usage["input_tokens"] / 1e6 * 0.05 + usage["output_tokens"] / 1e6 * 0.25
    src = {q["custom_id"]: q["params"]["messages"][0]["content"] for q in reqs}
    rows = []
    for cid, a in got.items():
        qc = quotecheck.check(a, src[cid])
        rows.append({"custom_id": cid, "summary": a["summary"], "value_relevance": a["value_relevance"],
                     "direction": a["direction"], "n_facts": len(a["facts"]),
                     "facts": json.dumps(a["facts"]), "quotes": qc["quotes"], "quotes_found": qc["found"]})
    d = m.merge(pd.DataFrame(rows), on="custom_id", how="left")
    d.to_csv(RESULTS / "filing_reader_trial.csv", index=False)
    hits = []
    for sym, acc, fact in KNOWN:
        x = d[d["accession"] == acc]
        hits.append((sym, fact, "; ".join(f for fs in x["facts"].dropna() for f in
                                         (json.loads(fs) and [y["fact"] for y in json.loads(fs)]))[:400]))
    n_files = d["accession"].nunique()
    L = ["# AI filing reader: $1 trial results", "",
         f"- Read {d['custom_id'].isin(got).sum()} of {len(d)} parts ({n_files} filings, {d['symbol'].nunique()} stocks). "
         f"Failed or refused: {usage['failed']}.",
         f"- Tokens in {usage['input_tokens']:,}, out {usage['output_tokens']:,}; cost about ${cost:.2f} "
         f"(${cost / max(n_files, 1):.4f} per filing).",
         f"- Quotes found verbatim: {int(d['quotes_found'].sum())} of {int(d['quotes'].sum())} "
         f"({d['quotes_found'].sum() / max(d['quotes'].sum(), 1):.0%}).",
         f"- Judged material: {(d['value_relevance'] == 'material').sum()} parts; minor "
         f"{(d['value_relevance'] == 'minor').sum()}; none {(d['value_relevance'] == 'none').sum()}.",
         "", "## Facts found by hand for the four holdings, and what the AI reported for that filing", "",
         "| Stock | Fact found by hand | AI facts for the same filing (start) |", "|---|---|---|"]
    L += [f"| {s} | {f} | {h.replace('|', '/') or 'NOTHING'} |" for s, f, h in hits]
    (RESULTS / "filing_reader_trial.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        prepare()
    else:
        run("--reuse" in sys.argv)
