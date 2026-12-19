"""Blinded backtest of the Partnership engine (AI kill filter + analyst + bear case) on Sharadar history.

The question: do the AI reads add anything on top of the numbers? The mechanical screens alone did not
beat the market (results/sharadar_backtest.md). Each June 2017-2025 the engine sees what it would have
seen then: the candidate list built from point-in-time Sharadar figures, the 10-K, latest 10-Q and 8-Ks
filed before the date, and deal filings for workouts. Names, tickers, web links and calendar years are
stripped from every document (2016 becomes Y-1 for a June 2017 read) and the prompt forbids outside
knowledge. Blinding cannot remove everything (product names, places, events), so hindsight can only
flatter the result: a win is a ceiling, a loss is decisive.

Two steps, so the API run needs no Sharadar data:
  python run_blind_partnership.py --prepare       # here, with ~/.cache/sharadar: candidates + 12m returns
  python run_blind_partnership.py --limit 6       # trial in GitHub Actions (needs ANTHROPIC_API_KEY)
  python run_blind_partnership.py                 # full run

Differences from the live run, to fit ~$45: per date the kill filter reads up to KILL_PER_DATE
generals/hidden assets (best trap_score first) plus up to WORKOUTS_PER_DATE workouts; the analyst reads
up to ANALYST_PER_DATE survivors (workouts first, then trap_score, as live). Positions are held 12 months
(live sells at the conservative value or after 2 years); unfilled weight earns T-bills (BIL).
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import deepread as dr
from buffett import events, filings, quotecheck
from buffett import partnership as pt
from run_blind_backtest import BLIND_NOTE, SUFFIXES, blind
import run_partnership as rp

HERE = Path(__file__).parent
RESULTS = HERE / "results"
CANDS = RESULTS / "blind_partnership_candidates.csv"
DATES = [pd.Timestamp(f"{y}-06-01") for y in range(2017, 2026)]
KILL_PER_DATE, GENERALS_PER_DATE, WORKOUTS_PER_DATE, ANALYST_PER_DATE = 55, 30, 8, 12


# ---------------------------------------------------------------- step 1: candidates (Sharadar, local)

def prepare() -> None:
    import run_sharadar_backtest as b
    data = b.load()
    adj, raw, unadj = data["adj"], data["raw"], data["unadj"]
    tick = data["tickers"]
    cik_of = tick["secfilings"].str.extract(r"CIK=(\d+)")[0].astype(float)
    by_cik = {int(c): t for t, c in cik_of.dropna().items()}
    bench = {s: b.yahoo(s) for s in ("IWM", "BIL")}
    rows = []
    for d in DATES:
        t0 = adj.index[adj.index.searchsorted(d, side="right")]
        t1 = adj.index[min(adj.index.searchsorted(d + pd.DateOffset(months=12), side="right"), len(adj) - 1)]
        sc = b.screen(b.facts(data["sf"], d), raw.loc[t0].dropna(), data["dv30"].loc[t0], unadj.loc[t0])
        sc = sc[~sc.index.duplicated()]
        sc["source"] = np.where(sc["near_general"], "general", np.where(sc["hidden"], "hidden_asset", ""))
        wo = events.find_workouts(d - pd.Timedelta(days=1)).sort_values("filed").drop_duplicates("cik", keep="last")
        wo["ticker"] = wo["cik"].map(by_cik)
        wo = wo[wo["ticker"].isin(sc.index)].set_index("ticker")
        sc.loc[wo.index, "source"] = "workout"
        sc = sc[sc["source"] != ""].join(wo[["cik", "form", "filed", "path", "event"]], how="left")
        sc["cik"] = sc["cik"].fillna(sc.index.to_series().map(cik_of))
        sc = sc[sc["cik"].notna()]
        fwd = b.forward(adj, data["actions"], sc.index, d, 12)
        bench_ret = {s: float(px.asof(t1) / px.asof(t0) - 1) for s, px in bench.items()}
        shares_then = sc["mcap"] / sc["traded"]          # as-traded share count, matching the filings
        z = lambda c: sc[c].fillna(0.0)
        cash, sti, rec, inv = z("cashneq"), z("investmentsc"), z("receivables"), z("inventory")
        f = pd.DataFrame({
            "date": d, "cik": sc["cik"].astype(int), "ticker": sc.index, "name": tick["name"].reindex(sc.index),
            "source": sc["source"], "price": sc["traded"], "shares_diluted": shares_then, "mcap_diluted": sc["mcap"],
            "cash": cash, "st_investments": sti, "receivables": rec, "inventory": inv,
            "other_current": (sc["assetsc"] - cash - sti - rec - inv).clip(lower=0), "liabilities": sc["liabilities"],
            "adj_ncav": sc["adj_ncav"], "adj_ncav_ps": sc["adj_ncav"] / shares_then, "price_to_adj_ncav": sc["p_ncav"],
            "ocf": sc["ocf"], "revenue": sc["revenue"], "debt_current": sc["debtc"],
            "buybacks": (-sc["net_issuance"]).clip(lower=0), "issuance": sc["net_issuance"].clip(lower=0),
            "dividends": sc["dividends"], "dilution_2y": sc["shares"] / sc["shares_2y"] - 1,
            "flagged": sc["flagged"], "dollar_volume": sc["dollar_volume"],
            "event_form": sc["form"], "event_filed": sc["filed"], "event_path": sc["path"], "event": sc["event"],
            "fwd_12m": fwd.reindex(sc.index), "iwm_12m": bench_ret["IWM"], "bil_12m": bench_ret["BIL"]})
        f["code_flags"] = [json.dumps(flags(r)) for _, r in f.iterrows()]
        f["trap_score"] = rp.trap_score(f.assign(code_flags=f["code_flags"].map(json.loads)))
        rows.append(f.dropna(subset=["fwd_12m"]))
        print(d.date(), f["source"].value_counts().to_dict(), flush=True)
    out = pd.concat(rows, ignore_index=True)
    out.to_csv(CANDS, index=False)
    print(f"{len(out)} candidate rows -> {CANDS}")


def flags(r: pd.Series) -> list[str]:
    """run_sharadar_backtest.screen's code flags, by name, for the figures block."""
    out = []
    burn = max(-(r["ocf"] if pd.notna(r["ocf"]) else 0), 0)
    if burn > 0 and (r["adj_ncav"] - r["mcap_diluted"]) / (burn / 12) < 24:
        out.append("cash runway under 24 months")
    if (r["debt_current"] if pd.notna(r["debt_current"]) else 0) > r["cash"] + r["st_investments"]:
        out.append("debt due within a year exceeds cash")
    if r["dilution_2y"] > 0.20:
        out.append("share count up more than 20% in 2 years")
    if r["issuance"] > 0.10 * r["mcap_diluted"]:
        out.append("stock issued over 10% of market cap in a year")
    if not r["revenue"] > 0:
        out.append("no revenue")
    return out


# ---------------------------------------------------------------- step 2: blinded reads (GitHub Actions)

def key(r) -> str:
    return f"{pd.Timestamp(r['date']):%Y%m%d}_{int(r['cik'])}"


def year_index(d: pd.Timestamp) -> pd.DataFrame:
    """Every 10-K filed in the 400 days before d (EDGAR full index; the submissions API only lists a
    company's latest ~1,000 filings, which misses older 10-Ks of busy filers)."""
    qs = pd.period_range(end=pd.Period(d, "Q"), periods=5, freq="Q")
    idx = pd.concat([events._index(q.year, q.quarter) for q in qs], ignore_index=True)
    return idx[(idx["form"] == "10-K") & (idx["filed"] < d) & (idx["filed"] >= d - pd.Timedelta(days=400))]


def tenk_before(cik: int, tenks: pd.DataFrame) -> str:
    own = tenks[tenks["cik"] == cik].sort_values("filed")
    if own.empty:
        return ""
    text = events.doc_text(own["path"].iloc[-1], 3_000_000)
    return dr.pack_document(filings.split_sections(text), text, limit=rp.LIMITS["10-K"], biz_cap=15_000,
                            mdna_cap=30_000, notes_first=True) if len(text) > 5000 else ""


COMMON = {"the", "and", "inc", "corp", "group", "holdings", "company", "international", "american", "united",
          "national", "general", "first", "global", "industries", "systems", "technologies", "health", "care",
          "energy", "capital", "financial", "resources", "services", "products", "trust", "bancorp"}


def blind_text(text: str, name: str, ticker: str, year: int) -> str:
    """run_blind_backtest.blind, plus: the name with any punctuation between its words ("Bed Bath & Beyond"),
    its first two words, and each distinctive capitalised word of the name (case-sensitive, so "option"
    in "stock option" survives while "Option Care" does not)."""
    words = [w for w in re.findall(r"[A-Za-z0-9']+", re.sub(SUFFIXES, " ", name, flags=re.I)) if len(w) > 1]
    if len(words) >= 2:
        text = re.sub(r"\W{1,5}".join(map(re.escape, words)), "the Company", text, flags=re.I)
        text = re.sub(r"\W{1,5}".join(map(re.escape, words[:2])), "the Company", text, flags=re.I)
    for w in words:
        if len(w) >= 3 and w.lower() not in COMMON:
            text = re.sub(rf"\b(?:{re.escape(w.title())}|{re.escape(w.upper())})\b", "the Company", text)
    return blind(text, name, ticker, year)


def docs_for(r: pd.Series, idx: pd.DataFrame, tenks: pd.DataFrame) -> dict[str, str]:
    d, cik = pd.Timestamp(r["date"]), int(r["cik"])
    rec = events.recent_filings(cik, d, idx[idx["filed"] < d])
    docs = {"10-K (latest annual report)": tenk_before(cik, tenks)}
    if rec["10-Q"]:
        docs["10-Q (latest quarter)"] = events.doc_text(rec["10-Q"][0], rp.LIMITS["10-Q"])
    if rec["8-K"]:
        docs["8-Ks (last 120 days)"] = "\n\n---\n\n".join(events.doc_text(p, 8000) for p in rec["8-K"])[:rp.LIMITS["8-K"]]
    if isinstance(r.get("event_path"), str):
        docs[f"{r['event_form']} ({r['event']})"] = events.doc_text(r["event_path"], rp.LIMITS["event"])
    # Sharadar has today's name; the filings use the name of the time (BioScrip, later Option Care),
    # so blind every name the company filed under as well.
    names = {r["name"] if isinstance(r["name"], str) else ""} | set(idx.loc[idx["cik"] == cik, "company"]) \
        | set(tenks.loc[tenks["cik"] == cik, "company"])
    ticker = re.sub(r"\d+$", "", r["ticker"])      # Sharadar renames reused tickers NUTR -> NUTR1
    out = {}
    for k, v in docs.items():
        for n in sorted(filter(None, names), key=len, reverse=True) or [""]:
            v = blind_text(v, n, ticker, d.year)        # idempotent: years are already Y-n after the first
        out[k] = v
    return {k: v for k, v in out.items() if v}


def figures(r: pd.Series) -> str:
    from buffett import graham
    return graham.facts_text(r.drop(["ticker", "name"]).to_dict() | {"code_flags": json.loads(r["code_flags"])})


def blinded(req: dict) -> dict:
    req["params"]["system"] += BLIND_NOTE
    return req


def select(c: pd.DataFrame, limit: int | None) -> pd.DataFrame:
    per = []
    for _, g in c.groupby("date"):
        wo = g[g["source"] == "workout"].sort_values("event_filed", ascending=False).head(WORKOUTS_PER_DATE)
        # Generals are small and score low on trap_score, so give them their own quota (the live run
        # reads every candidate; here hidden assets would crowd them out).
        gen = g[g["source"] == "general"].sort_values("trap_score", ascending=False).head(GENERALS_PER_DATE)
        hid = g[g["source"] == "hidden_asset"].sort_values("trap_score", ascending=False) \
            .head(KILL_PER_DATE - len(gen))
        rest = pd.concat([gen, hid])
        if limit:
            wo, rest = wo.head(1), rest.head(max(1, limit - 1))
        per.append(pd.concat([wo, rest]))
    return pd.concat(per, ignore_index=True)


def archived(reusable: set[str]) -> dict:
    """Earlier answers (results/llm_archive) for keys whose documents haven't changed, so a re-run pays
    only for new reads."""
    import gzip
    out = {}
    for f in sorted((RESULTS / "llm_archive").glob("*.jsonl.gz")):
        for line in gzip.open(f, "rt"):
            r = json.loads(line)
            cid = r.get("custom_id", "")
            if cid[2:] in reusable and r.get("status") == "succeeded" and r.get("stop_reason") == "end_turn":
                try:
                    out[cid] = json.loads(r["text"])
                except (json.JSONDecodeError, KeyError):
                    pass
    return out


_SUBMIT = dr.run_batch


def run_batch(client, reqs: list[dict], cache: dict) -> tuple[dict, dict]:
    have = {r["custom_id"]: cache[r["custom_id"]] for r in reqs if r["custom_id"] in cache}
    new = [r for r in reqs if r["custom_id"] not in cache]
    got, usage = _SUBMIT(client, new) if new else ({}, {"input_tokens": 0, "output_tokens": 0, "failed": 0})
    print(f"  {len(have)} answers reused, {len(new)} new", flush=True)
    return {**have, **got}, usage


def run(limit: int | None, years: list[int] | None, reuse: str | None = None) -> None:
    import anthropic
    client = anthropic.Anthropic()
    c = pd.read_csv(CANDS, parse_dates=["date", "event_filed"])
    if years:
        c = c[c["date"].dt.year.isin(years)]
    sel = select(c, limit)
    sel["key"] = sel.apply(key, axis=1)
    idx = {d: events.recent_index(d) for d in sel["date"].unique()}
    tenks = {d: year_index(d) for d in sel["date"].unique()}
    with ThreadPoolExecutor(6) as ex:
        docs = dict(zip(sel["key"], ex.map(lambda r: docs_for(r, idx[r["date"]], tenks[r["date"]]),
                                           [r for _, r in sel.iterrows()])))
    figs = {r["key"]: figures(r) for _, r in sel.iterrows()}
    cache = {}
    if reuse:   # earlier candidate file: reuse answers only where the key was, and still is, not a workout
        prev = pd.read_csv(reuse, parse_dates=["date"])
        prev["key"] = prev.apply(key, axis=1)
        same = set(prev.loc[prev["source"] != "workout", "key"]) & set(sel.loc[sel["source"] != "workout", "key"])
        cache = archived(same)
        print(f"{len(cache)} archived answers available for {len(same)} unchanged candidates", flush=True)
    docs = {k: v for k, v in docs.items() if v}
    print(f"documents for {len(docs)} of {len(sel)}", flush=True)

    kills, u1 = run_batch(client, [blinded(pt.kill_request(f"k-{k}", figs[k], docs[k])) for k in docs], cache)
    kills = {k[2:]: v for k, v in kills.items()}
    src = dict(zip(sel["key"], sel["source"]))
    alive = sel[sel["key"].isin([k for k, v in kills.items() if not pt.killed(v, src[k])])].copy()
    alive["o"] = alive["source"].map({"workout": 0, "general": 1, "hidden_asset": 2})
    alive = alive.sort_values(["date", "o", "trap_score"], ascending=[True, True, False]) \
        .groupby("date").head(ANALYST_PER_DATE)
    print(f"kill filter: {len(kills)} read, {len(alive)} sent on, {u1}", flush=True)
    reads, u2 = run_batch(client, [blinded(pt.analyst_request(f"a-{k}", figs[k], docs[k], kills[k]))
                                   for k in alive["key"]], cache)
    rows = []
    for k, v in reads.items():
        k = k[2:]
        r = sel[sel["key"] == k].iloc[0]
        qc = quotecheck.check(v["evidence"], "\n".join(docs[k].values()))
        if v.get("verdict") == "pass" and qc["share"] < rp.MIN_QUOTES_FOUND:
            v = {**v, "verdict": "fail_unverified_quotes"}
        rows.append({"cik": k, "date": r["date"], "ticker": r["ticker"], "name": r["name"], "price": r["price"],
                     "source": r["source"], "dollar_volume": r["dollar_volume"], "fwd_12m": r["fwd_12m"],
                     "quotes_found": f"{qc['found']}/{qc['quotes']}", **{x: v[x] for x in v if x != "evidence"},
                     "evidence": json.dumps(v["evidence"])})
    orig = pt.bear_request
    pt.bear_request = lambda *a, **kw: blinded(orig(*a, **kw))
    dr.run_batch = lambda client, reqs, poll=60: run_batch(client, reqs, cache)   # bear_check calls dr.run_batch
    try:
        u3 = rp.bear_check(client, rows, figs, docs, reads)
    finally:
        pt.bear_request, dr.run_batch = orig, _SUBMIT
    out = pd.DataFrame(rows)
    stem = "blind_partnership_trial" if limit else "blind_partnership"
    out.to_csv(RESULTS / f"{stem}_reads.csv", index=False)
    pd.DataFrame([{"key": k, "fwd_12m": sel.set_index("key").at[k, "fwd_12m"], "source": src[k],
                   "killed": pt.killed(v, src[k])} for k, v in kills.items()]) \
        .to_csv(RESULTS / f"{stem}_kill.csv", index=False)
    cost = 0.5 * (u1["input_tokens"] * 0.10 + u1["output_tokens"] * 0.50
                  + (u2["input_tokens"] + u3["input_tokens"]) * 4 + (u2["output_tokens"] + u3["output_tokens"]) * 20) / 1e6
    report(c, sel, out, kills, src, cost, stem)


def report(c, sel, out, kills, src, cost, stem) -> None:
    lines = ["# Blinded backtest of the Partnership engine (Sharadar, June 2017-2025)", "",
             "Each June the engine read blinded filings (no names, tickers or calendar years) for that date's "
             f"candidates: up to {KILL_PER_DATE} generals/hidden assets (least trap-like first) and "
             f"{WORKOUTS_PER_DATE} workouts through the kill filter, up to {ANALYST_PER_DATE} survivors through the "
             "analyst, then the bear case. Picks sized by the live portfolio rules, held 12 months; unfilled "
             "weight earns T-bills. Delisted names count (acquisition price, or half the last trade).", "",
             "| June | Picks | Picks + T-bills | All candidates (mean) | Candidates (median) | IWM |",
             "|---|---|---|---|---|---|"]
    fund, iwm, cand = [], [], []
    for d, g in c.groupby("date"):
        o = out[out["date"] == d] if len(out) else out
        picks = rp.portfolio(o) if len(o) else []
        w = sum(p["weight"] for p in picks)
        fr = o.set_index("ticker")["fwd_12m"] if len(o) else pd.Series(dtype=float)
        r = sum(p["weight"] * fr[p["symbol"]] for p in picks) + (1 - w) * g["bil_12m"].iloc[0]
        fund.append(r); iwm.append(g["iwm_12m"].iloc[0]); cand.append(g["fwd_12m"].mean())
        names = ", ".join(f"{p['symbol']} {fr[p['symbol']]:+.0%}" for p in picks) or "(cash)"
        lines.append(f"| {d:%Y} | {names} | {r:+.1%} | {g['fwd_12m'].mean():+.1%} | {g['fwd_12m'].median():+.1%} "
                     f"| {iwm[-1]:+.1%} |")
    cg = lambda s: np.prod([1 + x for x in s]) ** (1 / len(s)) - 1
    lines += ["", f"Compound per year: engine {cg(fund):+.1%}, all candidates {cg(cand):+.1%}, IWM {cg(iwm):+.1%}.", ""]
    k = pd.DataFrame([{"fwd": sel.set_index("key").at[x, "fwd_12m"], "killed": pt.killed(v, src[x])}
                      for x, v in kills.items()])
    stat = lambda s: f"{len(s)} reads, median {s.median():+.1%}, mean {s.mean():+.1%}, lost >30% {(s <= -0.3).mean():.0%}"
    lines += ["## Did each AI step help?", "",
              f"- Kill filter, killed: {stat(k[k.killed].fwd)}",
              f"- Kill filter, survived: {stat(k[~k.killed].fwd)}"]
    if len(out):
        lines += [f"- Analyst pass (after quote and bear checks): {stat(out[out.verdict == 'pass'].fwd_12m)}",
                  f"- Analyst fail: {stat(out[out.verdict != 'pass'].fwd_12m)}"]
    lines += ["", f"API cost about ${cost:.2f}.", "",
              "Hindsight can only flatter these picks: treat a win as a ceiling and a loss as decisive. "
              "The forward paper fund decides."]
    (RESULTS / f"{stem}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--limit", type=int, help="trial: about N reads per date")
    ap.add_argument("--years", type=int, nargs="*")
    ap.add_argument("--reuse", help="earlier candidates CSV: reuse archived answers for unchanged candidates")
    a = ap.parse_args()
    prepare() if a.prepare else run(a.limit, a.years, a.reuse)


if __name__ == "__main__":
    main()
