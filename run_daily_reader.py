"""Daily reader: every new SEC filing of every universe stock, read once and remembered.

Jonathan, 24 Dec 2026 (card): "Yes, all 4,300 (~$34/mo)": read every new filing of all ~4,300 universe stocks
from now on; when a screen first looks at a stock, read its past year once. His reason: "How can an accurate
decision be made with incomplete data?"

Each run:
1. Lists every filing in EDGAR's daily indexes since the last day done (paper/reader/state.json), keeps those
   of universe companies (paper/shadows/universe.csv, plus every fund pick and shadow holding).
2. Backfill: every stock a screen has looked at (fund picks files, shadow cohorts) that has not been
   backfilled gets every filing of its past 365 days added (paper/reader/backfilled.csv), ten stocks a run.
3. Skips filings already in the reading ledger. Insider Forms 3/4/5, 144 and passive 13Gs are parsed free
   (buffett/ownership.py). Everything else, 13Ds included, is read by Haiku on the Batch API, every page
   (parts of ~300k characters, nothing truncated), with the trial's prompt (run_filing_reader.py).
4. Logs each read (scope "parsed" or "ai") to paper/reader/ledger/<month>.csv.gz, keeps every answer in
   paper/reader/answers/<day>.jsonl.gz, and writes paper/reader/today.md: the filings judged material,
   holdings first.

Spending guard: the estimate (characters / 3.6, plus 27% because the trial billed that much more) must be
under $6 for one run and under $60 for the calendar month (paper/reader/spend.csv, real billed cost);
otherwise the run reads nothing, says so in today.md, and exits non-zero so the failure shows.

  python run_daily_reader.py --dry-run     # list and estimate only, no API calls
  python run_daily_reader.py               # GitHub Actions (needs ANTHROPIC_API_KEY)
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from buffett import freshness, ownership, reads  # noqa: E402
from buffett.fetch import _get, _sec_limiter, SEC_USER_AGENT  # noqa: E402
from run_filing_reader import MODEL, SCHEMA, SYSTEM, parts  # noqa: E402

OUT = HERE / "paper" / "reader"
STATE = OUT / "state.json"
SPEND = OUT / "spend.csv"
BACKFILLED = OUT / "backfilled.csv"
DAILY = "https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/form.{d:%Y%m%d}.idx"
RUN_CAP, MONTH_CAP = 6.00, 60.00
START = pd.Timestamp("2026-12-24")      # first day of filings read by this run (earlier ones: backfill)
BACKFILL_PER_RUN = 10                   # past-year reads spread over runs so one run stays under its cap
PASSIVE = ("SCHEDULE 13G", "SCHEDULE 13G/A", "SC 13G", "SC 13G/A")


def parsed_free(form: str) -> bool:
    return form in reads.STRUCTURED or form in PASSIVE


def day_index(d: pd.Timestamp) -> pd.DataFrame | None:
    r = _get(DAILY.format(y=d.year, q=(d.month - 1) // 3 + 1, d=d), _sec_limiter, {"User-Agent": SEC_USER_AGENT})
    if r is None:
        return None                                  # weekend, holiday or not posted yet
    rows = []
    for line in r.text.splitlines():
        m = re.match(r"^(.+?)\s{2,}(.+?)\s{2,}(\d+)\s+(\d{8})\s+(\S+)\s*$", line)
        if m and m.group(5).startswith("edgar/data/"):
            rows.append({"form": m.group(1).strip(), "cik": int(m.group(3)),
                         "filed": pd.Timestamp(m.group(4)), "accession": m.group(5).rsplit("/", 1)[1][:-4]})
    return pd.DataFrame(rows)


def watched() -> dict[int, str]:
    """CIK -> symbol for the universe plus every fund pick and shadow holding."""
    uni = pd.read_csv(HERE / "paper" / "shadows" / "universe.csv").dropna(subset=["cik"])
    out = {int(c): t for t, c in zip(uni["ticker"], uni["cik"])}
    for c, s in looked_at().items():
        out.setdefault(c, s)
    return out


def looked_at() -> dict[int, str]:
    """Stocks a screen has looked at: fund picks files and shadow cohorts."""
    from run_fund import cik_of
    out = {}
    for f in sorted((HERE / "paper").glob("picks_*.json")):
        for p in json.load(open(f)).get("picks", []):
            c = p.get("cik") or cik_of(p.get("symbol", ""))
            if c:
                out[int(c)] = p.get("symbol") or p.get("ticker")
    for f in sorted((HERE / "paper" / "shadows").glob("*/*.json")):
        for p in json.load(open(f))["picks"]:
            out[int(p["cik"])] = p["ticker"]
    return out


def to_read(today: pd.Timestamp) -> tuple[pd.DataFrame, list[pd.Timestamp], list[int]]:
    state = json.loads(STATE.read_text()) if STATE.exists() else {"last_day": str((START - pd.Timedelta(days=1)).date())}
    days = [d for d in pd.bdate_range(pd.Timestamp(state["last_day"]) + pd.Timedelta(days=1), today - pd.Timedelta(days=1))]
    w = watched()
    frames, done_days = [], []
    for d in days:
        ix = day_index(d)
        if ix is None:
            continue
        done_days.append(d)
        frames.append(ix[ix["cik"].isin(w)])
    bf_done = set(pd.read_csv(BACKFILLED)["cik"].astype(int)) if BACKFILLED.exists() else set()
    new_bf = [c for c in looked_at() if c not in bf_done][:BACKFILL_PER_RUN]
    for c in new_bf:
        f = freshness.filings(c)
        if f is not None:
            f = f[(f["filed"] > today - pd.Timedelta(days=365)) & (f["filed"] < START)]
            frames.append(f.assign(cik=c)[["form", "cik", "filed", "accession"]])
    todo = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["form", "cik", "filed", "accession"])
    todo = todo.drop_duplicates("accession")
    have = reads.load()
    todo = todo[~todo["accession"].isin(set(have.loc[have["scope"].isin(reads.COUNTS_AS_READ), "accession"]))]
    todo["symbol"] = todo["cik"].map(w)
    return todo, done_days, new_bf


def month_spent(month: str) -> float:
    if not SPEND.exists():
        return 0.0
    s = pd.read_csv(SPEND)
    return float(s.loc[s["date"].str.startswith(month), "cost"].sum())


def main(dry: bool) -> None:
    from buffett import deepread as dr
    today = pd.Timestamp(date.today())
    month = f"{today:%Y-%m}"
    todo, days, new_bf = to_read(today)
    print(f"{len(todo)} filings to read ({len(days)} index days, {len(new_bf)} stocks to backfill)")
    rows, reqs, meta = [], [], []
    for f in todo.itertuples():
        if parsed_free(f.form):
            raw = freshness.raw_filing(f.cik, f.accession)
            text = ownership.read_structured(f.form, raw) if raw else None
            if text and not text.startswith("could not parse"):
                rows.append({"symbol": f.symbol, "cik": str(f.cik), "accession": f.accession, "form": f.form,
                             "filed": f"{f.filed:%Y-%m-%d}", "reader": "parser", "scope": "parsed",
                             "summary": " | ".join(text.splitlines())[:600], "effect": reads.insider_effect(text)})
                continue
        text = freshness.filing_text(f.cik, f.accession, every=True)
        ps = parts(text)
        for i, p in enumerate(ps):
            cid = f"dr-{len(reqs):05d}"
            head = (f"Company: {f.symbol}. Filing: {f.form} filed {f.filed:%Y-%m-%d}, accession {f.accession}"
                    + (f", part {i + 1} of {len(ps)}" if len(ps) > 1 else "") + ".")
            reqs.append(dr.request(cid, MODEL, SYSTEM, SCHEMA, f"{head}\n\n<filing>\n{p}\n</filing>", "low", 8000))
            meta.append({"custom_id": cid, "symbol": f.symbol, "cik": f.cik, "accession": f.accession,
                         "form": f.form, "filed": f"{f.filed:%Y-%m-%d}", "part": i + 1, "parts": len(ps),
                         "chars": len(p)})
    m = pd.DataFrame(meta)
    est = 0.0 if m.empty else ((m["chars"].sum() / 3.6 + len(m) * 900) / 1e6 * 0.05 + len(m) * 1500 / 1e6 * 0.25) * 1.27
    spent = month_spent(month)
    L = [f"# Daily filing reader, {today:%Y-%m-%d}", "",
         f"- Index days read: {', '.join(f'{d:%d %b}' for d in days) or 'none new'}; backfilled stocks: {len(new_bf)}.",
         f"- Filings: {len(todo)}; parsed free: {len(rows)}; for the AI: {m['accession'].nunique() if len(m) else 0} "
         f"in {len(m)} parts. Estimated ${est:.2f}; spent this month ${spent:.2f}."]
    if dry:
        print("\n".join(L))
        return
    if est > RUN_CAP or spent + est > MONTH_CAP:
        L.append(f"- NOT READ: the estimate breaks the cap (${RUN_CAP:.0f} a run, ${MONTH_CAP:.0f} a month). "
                 "Nothing was logged for the AI part, so these filings stay unread; ask Jonathan.")
        reads.log_bulk(rows, month)
        (OUT / "today.md").write_text("\n".join(L) + "\n")
        sys.exit("\n".join(L))
    cost, got = 0.0, {}
    if reqs:
        import anthropic
        client = anthropic.Anthropic()
        got, usage = dr.run_batch(client, reqs, poll=60)
        cost = usage["input_tokens"] / 1e6 * 0.05 + usage["output_tokens"] / 1e6 * 0.25
        L.append(f"- Billed: {usage['input_tokens']:,} tokens in, {usage['output_tokens']:,} out, about ${cost:.2f}; "
                 f"failed or refused parts: {usage['failed']} (those filings stay unread and are retried next run).")
        OUT.joinpath("answers").mkdir(parents=True, exist_ok=True)
        with gzip.open(OUT / "answers" / f"{today:%Y-%m-%d}.jsonl.gz", "wt") as fh:
            for cid, a in got.items():
                fh.write(json.dumps({**m.set_index("custom_id").loc[cid].to_dict(), "answer": a}, default=str) + "\n")
        for acc, g in m.groupby("accession"):
            ans = [got.get(c) for c in g["custom_id"]]
            if any(a is None for a in ans):
                continue                              # a part failed: not logged, so it is read again
            rel = "material" if any(a["value_relevance"] == "material" for a in ans) else \
                "minor" if any(a["value_relevance"] == "minor" for a in ans) else "none"
            dirs = [a["direction"] for a in ans if a["value_relevance"] == "material"]
            r0 = g.iloc[0]
            rows.append({"symbol": r0["symbol"], "cik": str(r0["cik"]), "accession": acc, "form": r0["form"],
                         "filed": r0["filed"], "reader": MODEL, "scope": "ai",
                         "summary": " / ".join(a["summary"] for a in ans)[:600],
                         "effect": f"{rel}" + (f", direction {max(dirs, key=abs):+d}" if dirs else "")})
    reads.log_bulk(rows, month)
    with SPEND.open("a") as fh:
        if SPEND.stat().st_size == 0:
            fh.write("date,filings,parts,cost\n")
        fh.write(f"{today:%Y-%m-%d},{len(todo)},{len(m)},{cost:.4f}\n")
    if days:
        STATE.write_text(json.dumps({"last_day": f"{max(days):%Y-%m-%d}"}))
    if new_bf:
        pd.DataFrame({"cik": new_bf, "date": f"{today:%Y-%m-%d}"}).to_csv(
            BACKFILLED, mode="a", header=not BACKFILLED.exists(), index=False)
    hold = set(looked_at().values())
    mat = [r for r in rows if r["effect"].startswith("material")]
    mat.sort(key=lambda r: (r["symbol"] not in hold, r["symbol"]))
    L += ["", "## Judged material (stocks the engine owns or has screened first)", ""]
    L += [f"- {r['symbol']} {r['form']} {r['filed']} ({r['effect']}): {r['summary'][:300]}" for r in mat[:80]] or ["- none"]
    (OUT / "today.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:6]))


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
