"""Partnership engine (v2): run like the early Buffett Partnership, on modern SEC filings.

  python run_partnership.py --dry-run                 # candidates and token estimate, no API calls
  python run_partnership.py                           # full run (needs ANTHROPIC_API_KEY)
  python run_partnership.py --universe-csv FILE       # reuse a priced universe from run_deepread.py

Pipeline
  1. Code (buffett/graham.py): haircut NCAV, diluted shares, burn vs margin, debt due vs cash, dilution.
  2. Candidates: Generals (price <= 1.0 x haircut NCAV), Workouts (tender offers, mergers, going-private,
     spin-offs filed in the last 120 days), Hidden-asset leads (price below book, cash-generative).
  3. Kill filter (Haiku): six trap tests with verbatim quotes. Any red = out.
  4. Analyst (Opus): play, conservative and downside values, probability, timeline, quoted evidence.
  5. Quote check (buffett/quotecheck.py): every quote the analyst gives must really be in the documents it
     read; a pass with fewer than 80% of its quotes found is dropped as unproven.
  6. Portfolio, partnership style (rules below), written to paper/picks_partnership_<date>.json.

Portfolio rules (after the 1956-69 partnership letters, scaled to a small account):
  - Generals and hidden assets: up to 8 positions; the two best 15% each, the rest 10%; at most 70% total.
  - Workouts: up to 4 at 7.5% each (at most 30%), only if the expected annualized return after
    break risk is >= 12%. Buffett used workouts as his alternative to idle cash.
  - Whatever is not filled stays in cash. Nothing is forced.
  - Review quarterly. Sell a General near its conservative value or after two years; hold a Workout
    to completion unless the deal breaks.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import events, filings, graham, quotecheck
from buffett import deepread as dr
from buffett import partnership as pt

HERE = Path(__file__).parent
RESULTS, PAPER = HERE / "results", HERE / "paper"
MAX_HIDDEN, MAX_WORKOUTS, MAX_ANALYST = 300, 80, 150
MIN_QUOTES_FOUND = 0.8
LIQUIDITY = json.loads((PAPER / "fund" / "config.json").read_text())["liquidity"]


def round_trip(dollar_volume) -> float:
    """Cost in and out at the fund's liquidity tiers (0.5%/1%/2% a side by 30-day dollar volume);
    the worst tier when volume is unknown."""
    tiers = LIQUIDITY["cost_tiers"]
    if dollar_volume is None or pd.isna(dollar_volume):
        return 2 * tiers[-1][1]
    return 2 * next(c for floor, c in tiers if dollar_volume >= floor)


MIN_NET_SPREAD = 0.03
LIMITS = {"10-K": 140_000, "10-Q": 70_000, "8-K": 25_000, "event": 90_000}


def tenk_doc(cik: int) -> str:
    k = filings.list_10ks(cik, n=1)
    if not k:
        return ""
    text = filings.filing_text(cik, k[0])
    # Generals and hidden assets live in the notes: small Business/MD&A budgets, notes guaranteed a place.
    return dr.pack_document(filings.split_sections(text), text, limit=LIMITS["10-K"], biz_cap=15_000,
                            mdna_cap=30_000, notes_first=True) if len(text) > 5000 else ""


READ_THROUGH: dict[int, str | None] = {}


def docs_for(row: pd.Series, idx: pd.DataFrame, today: pd.Timestamp) -> dict[str, str]:
    cik = int(row["cik"])
    from buffett import freshness
    docs = {"10-K (latest annual report)": tenk_doc(cik)}
    # v1.4: the newest 10-Q, the newest earnings release with its press-release exhibit (results and
    # guidance) and the later 8-Ks; the date of the newest one read goes on the pick as read_through.
    recent, READ_THROUGH[cik] = freshness.recent_reports(cik, today, {"10-Q": LIMITS["10-Q"], "8-K": LIMITS["8-K"]})
    docs.update(recent)
    if isinstance(row.get("event_path"), str):
        docs[f"{row['event_form']} ({row['event']}, filed {row['event_filed']:%Y-%m-%d})"] = \
            events.doc_text(row["event_path"], LIMITS["event"])
    return docs


def candidates(uni: pd.DataFrame, today: pd.Timestamp, idx: pd.DataFrame) -> pd.DataFrame:
    bs = graham.balance_sheet(today)
    d = uni.reindex(columns=["cik", "ticker", "name", "price", "shares", "dollar_volume"]).rename(columns={"shares": "shares_universe"}) \
        .set_index("cik").join(bs, how="left")
    d = graham.graham_numbers(d)
    # Trailing-twelve-month cash flow for every name that could become a candidate: the annual figure
    # alone can be 15 months old, long enough for a cushion to melt (backlog 33).
    maybe = d.index[d["near_general"] | (d["equity"] > d["mcap_diluted"])]
    with ThreadPoolExecutor(6) as ex:
        ttm = dict(zip(maybe, ex.map(lambda c: graham.ttm_ocf(int(c), today), maybe)))
    ttm = pd.Series({c: v for c, v in ttm.items() if v is not None}, dtype=float)
    print(f"ttm cash flow: {len(ttm)} of {len(maybe)} possible candidates updated from 10-Qs", flush=True)
    d.loc[ttm.index, "ocf"] = ttm
    d = graham.graham_numbers(d)
    d["source"] = ""
    d.loc[d["near_general"], "source"] = "general"
    book_ok = (d["equity"] > d["mcap_diluted"]) & ((d["ocf"] > 0) | d["returns_capital"]) & (d["source"] == "")
    hidden = d[book_ok].assign(pb=lambda x: x["mcap_diluted"] / x["equity"]).nsmallest(MAX_HIDDEN, "pb").index
    d.loc[hidden, "source"] = "hidden_asset"
    ev = pd.concat([events.find_workouts(today), events.find_dissolutions(today, d.index)]) \
        .sort_values("filed").drop_duplicates("cik", keep="last").set_index("cik")
    ev = ev[ev.index.isin(d.index)].tail(MAX_WORKOUTS)
    d.loc[ev.index, "source"] = "workout"
    d = d.join(ev.rename(columns={"form": "event_form", "filed": "event_filed", "path": "event_path"})
               [["event_form", "event", "event_filed", "event_path"]], how="left")
    return d[d["source"] != ""].reset_index()


def trap_score(d: pd.DataFrame) -> pd.Series:
    """Order in which kill-filter survivors reach the analyst (only MAX_ANALYST are read). On Sharadar
    2017-2026, within the candidate list, bigger companies that don't dilute, buy back stock and carry
    no code flags did far better: the best fifth by this score had a median 12-month return of +6.7%
    with 16% losing over 30%; the worst fifth -8.2% with 35%, the best ahead in 8 of 9 years. Ordering
    by cheapness alone was ahead in only 4 of 9 years (results/sharadar_features.md)."""
    z = lambda c: d[c] if c in d else pd.Series(np.nan, index=d.index)
    buyback_yield = z("buybacks").fillna(0) / d["mcap_diluted"]
    score = (d["mcap_diluted"].rank(pct=True) + (-z("dilution_2y")).rank(pct=True).fillna(0.5)
             + buyback_yield.rank(pct=True))
    flagged = z("code_flags").apply(lambda f: bool(f) if isinstance(f, list) else False)
    return score - flagged.astype(float)


def portfolio(reads: pd.DataFrame) -> list[dict]:
    p = reads[reads["verdict"] == "pass"].copy()
    p["mos"] = p["conservative_value_ps"] / p["price"]
    prob = p["event_probability"].clip(0, 1)
    exp_value = prob * p["conservative_value_ps"] + (1 - prob) * p["downside_value_ps"]
    years = (p["months_to_realise"].clip(lower=1)) / 12
    # Workouts pay the round trip at the stock's own liquidity tier (1% in and out for a liquid deal,
    # 4% for a thin one), and a short deal can't clear the hurdle on annualising alone: the net
    # spread itself must be at least MIN_NET_SPREAD.
    p["round_trip"] = p.get("dollar_volume", pd.Series(float("nan"), index=p.index)).map(round_trip)
    p["net_spread"] = (exp_value - p["round_trip"] * p["price"]) / p["price"] - 1
    p["annualized"] = (1 + p["net_spread"]).clip(lower=0) ** (1 / years) - 1
    gens = p[(p["play"].isin(["general", "hidden_asset"])) & (p["mos"] >= 1.5)
             & (p["downside_value_ps"] >= 0.8 * p["price"])].sort_values("rank_score", ascending=False).head(8)
    wos = p[(p["play"] == "workout") & (p["annualized"] >= 0.12) & (p["net_spread"] >= MIN_NET_SPREAD)].sort_values("annualized", ascending=False).head(8)
    picks = []
    for i, (_, r) in enumerate(gens.iterrows()):
        picks.append({"symbol": r["ticker"], "play": r["play"], "weight": 0.15 if i < 2 else 0.10,
                      "price": r["price"], "conservative_value": r["conservative_value_ps"], "downside_value": r["downside_value_ps"],
                      "read_through": READ_THROUGH.get(int(r["cik"])), "reason": r["valuation_basis"]})
    while sum(x["weight"] for x in picks) > 0.70 + 1e-9:
        picks[-1]["weight"] = round(picks[-1]["weight"] - 0.05, 2)
        if picks[-1]["weight"] <= 0:
            picks.pop()
    for _, r in wos.iterrows():
        picks.append({"symbol": r["ticker"], "play": "workout", "weight": 0.075,
                      "price": r["price"], "conservative_value": r["conservative_value_ps"], "downside_value": r["downside_value_ps"],
                      "probability": r["event_probability"], "months": r["months_to_realise"],
                      "expected_annualized": round(float(r["annualized"]), 3),
                      "net_spread": round(float(r["net_spread"]), 3), "read_through": READ_THROUGH.get(int(r["cik"])),
                      "reason": r["valuation_basis"]})
    return picks


def bear_check(client, rows: list[dict], figs: dict, docs: dict, reads: dict) -> dict:
    """Bear case: an independent read on each pass that argues only how the buy loses 30%+. A pass is
    dropped when the bear read says a quoted fact breaks the downside value and at least one of its
    quotes is found in the filings, or when the bear read is missing (fail closed). Returns usage."""
    passes = [r for r in rows if r.get("verdict") == "pass"]
    if not passes:
        return {"input_tokens": 0, "output_tokens": 0}
    bears, usage = dr.run_batch(client, [pt.bear_request(f"b-{r['cik']}", figs[r["cik"]], docs[r["cik"]],
                                                         reads[f"a-{r['cik']}"]) for r in passes])
    for r in passes:
        b = bears.get(f"b-{r['cik']}")
        if b is None:
            r["verdict"], r["bear_case"] = "fail_no_bear_read", ""
            print(f"{r['ticker']}: no bear-case answer; pass dropped")
            continue
        qc = quotecheck.check(b["points"], "\n".join(docs[r["cik"]].values()))
        r["bear_case"], r["bear_value_ps"] = json.dumps(b), b["bear_value_ps"]
        if b["verdict"] == "drop" and b["breaks_downside"] and qc["found"] > 0:
            r["verdict"] = "fail_bear_case"
            print(f"{r['ticker']}: bear case breaks the downside ({b['bear_value_ps']} a share): {b['summary']}")
        else:
            print(f"{r['ticker']}: survives the bear case ({b['bear_value_ps']} a share): {b['summary']}")
    return usage


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--universe-csv")
    ap.add_argument("--limit", type=int, help="trial: read only N candidates")
    a = ap.parse_args()
    today = pd.Timestamp(date.today())
    stamp = f"{today:%Y-%m-%d}"
    RESULTS.mkdir(exist_ok=True)

    if a.universe_csv:
        uni = pd.read_csv(a.universe_csv)
    else:
        from run_deepread import build_universe
        uni = build_universe(today)
    idx = events.recent_index(today)
    cand = candidates(uni, today, idx)
    if a.limit:
        cand = cand.groupby("source", group_keys=False).head(max(1, a.limit // 3))
    print(cand["source"].value_counts().to_string(), flush=True)
    cand.drop(columns=["code_flags"]).to_csv(RESULTS / f"partnership_candidates_{stamp}.csv", index=False)

    with ThreadPoolExecutor(6) as ex:
        docs = dict(zip(cand["cik"], ex.map(lambda r: docs_for(r, idx, today), [r for _, r in cand.iterrows()])))
    figs = {int(r["cik"]): graham.facts_text(r) for _, r in cand.iterrows()}
    chars = sum(len(v) for d in docs.values() for v in d.values())
    print(f"documents: {len(docs)} companies, ~{chars / 4 / 1e6:.1f}M tokens for the kill pass "
          f"(about ${chars / 4 / 1e6 * 0.10 * 0.5:.0f} at batch prices)", flush=True)
    if a.dry_run:
        return

    import anthropic
    client = anthropic.Anthropic()
    kills, u1 = dr.run_batch(client, [pt.kill_request(f"k-{c}", figs[c], docs[c]) for c in docs if docs[c]])
    kills = {int(k[2:]): v for k, v in kills.items()}
    src = dict(zip(cand["cik"], cand["source"]))
    alive = cand[cand["cik"].isin([c for c, k in kills.items() if not pt.killed(k, src[c])])].copy()
    order = {"workout": 0, "general": 1, "hidden_asset": 2}
    alive["o"] = alive["source"].map(order)
    alive["trap_score"] = trap_score(alive)
    alive = alive.sort_values(["o", "trap_score"], ascending=[True, False]).head(MAX_ANALYST)
    print(f"kill filter: {len(kills)} read, {len(alive)} survivors sent on, {u1}", flush=True)
    reads, u2 = dr.run_batch(client, [pt.analyst_request(f"a-{c}", figs[c], docs[c], kills[c]) for c in alive["cik"]])

    rows = []
    for k, v in reads.items():
        c = int(k[2:])
        r = cand[cand["cik"] == c].iloc[0]
        qc = quotecheck.check(v["evidence"], "\n".join(docs[c].values()))
        if v.get("verdict") == "pass" and qc["share"] < MIN_QUOTES_FOUND:
            print(f"{r['ticker']}: only {qc['found']}/{qc['quotes']} quotes found in the filings; pass dropped")
            v = {**v, "verdict": "fail_unverified_quotes"}
        rows.append({"cik": c, "ticker": r["ticker"], "name": r["name"], "price": r["price"], "source": r["source"],
                     "dollar_volume": r["dollar_volume"],
                     "quotes_found": f"{qc['found']}/{qc['quotes']}", "quotes_missing": json.dumps(qc["missing"]),
                     "price_to_adj_ncav": r["price_to_adj_ncav"], **{x: v[x] for x in v if x != "evidence"},
                     "evidence": json.dumps(v["evidence"]), "fields_to_verify": "; ".join(v["fields_to_verify"])})
    u3 = bear_check(client, rows, figs, docs, reads)
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS / f"partnership_reads_{stamp}.csv", index=False)
    pd.DataFrame([{"cik": c, **{f: k[f]["status"] for f in pt.KILL_SCHEMA["required"][:6]},
                   "hidden_asset_lead": k["hidden_asset_lead"], "event_lead": k["event_lead"]}
                  for c, k in kills.items()]).to_csv(RESULTS / f"partnership_kill_{stamp}.csv", index=False)

    picks = portfolio(out) if len(out) else []
    cost = 0.5 * (u1["input_tokens"] * 0.10 + u1["output_tokens"] * 0.50
                  + (u2["input_tokens"] + u3["input_tokens"]) * 4
                  + (u2["output_tokens"] + u3["output_tokens"]) * 20) / 1e6
    batch = {"batch": f"partnership-{stamp}", "date": stamp, "benchmark": "IWM", "weighted": True,
             "picked_by": f"run_partnership.py: {dr.TRIAGE_MODEL} kill filter on {len(kills)}, "
                          f"{dr.DEEP_MODEL} analyst on {len(reads)}",
             "rules": "Generals/hidden assets up to 8 (15%/10%, max 70%); workouts up to 4 at 7.5%; rest cash.",
             "api_cost_usd": round(cost, 2), "cash_weight": round(1 - sum(p["weight"] for p in picks), 3),
             "picks": picks}
    target = RESULTS / f"partnership_trial_{stamp}.json" if a.limit else PAPER / f"picks_partnership_{stamp}.json"
    if target.exists() and not a.limit:
        raise SystemExit(f"{target} exists; past picks are never edited")
    target.write_text(json.dumps(batch, indent=1, default=float) + "\n")
    print(f"{len(picks)} picks, cash {batch['cash_weight']:.0%} -> {target}; API cost about ${cost:.2f}")


if __name__ == "__main__":
    main()
