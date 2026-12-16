"""Phase 1: screen the S&P 500 on Buffett's seven quantitative tests and rank compounders.

Usage:  python run_phase1.py [--no-fetch] [--top 25]
Outputs go to ./results/.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import fetch, normalize, metrics

# Balance-sheet businesses where gross margin, SG&A and ROIC don't apply.
# Payment networks and ratings/data firms (Visa, Moody's) stay in the main group.
FINANCIAL_SUBINDUSTRIES = {
    "Asset Management & Custody Banks", "Property & Casualty Insurance", "Diversified Banks",
    "Investment Banking & Brokerage", "Regional Banks", "Life & Health Insurance",
    "Consumer Finance", "Multi-line Insurance", "Multi-Sector Holdings", "Reinsurance",
    "Commercial & Residential Mortgage Finance",
}
FINANCIAL_METRICS = ["roe", "debt_to_earnings", "retained_earnings_test"]
CHECK_NAMES = ["MCO", "V", "COST", "AAPL", "MA", "SPGI", "MSFT", "BRK.B", "KO", "AXP"]
OUT = Path(__file__).parent / "results"


def score(row: pd.Series, metric_list: list[str]) -> tuple[int, int]:
    vals = [row.get(f"{m}_pass") for m in metric_list]
    evaluated = [v for v in vals if v is True or v is False]
    return sum(bool(v) for v in evaluated), len(evaluated)


def quality(df: pd.DataFrame, cols: dict[str, bool]) -> pd.Series:
    """Tie-breaker: average percentile of the medians (higher = better)."""
    ranks = [df[c].rank(pct=True, ascending=higher) for c, higher in cols.items() if c in df]
    return pd.concat(ranks, axis=1).mean(axis=1, skipna=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    uni = fetch.load_sp500()
    if not args.no_fetch:
        fetch.fetch_all(uni)

    rows, yearly, coverage = [], [], []
    for _, c in uni.iterrows():
        facts = fetch.fetch_companyfacts(c.CIK)
        base = {"symbol": c.Symbol, "name": c.Security, "sector": c["GICS Sector"],
                "sub_industry": c["GICS Sub-Industry"]}
        if not facts:
            coverage.append({**base, "status": "no SEC data"})
            continue
        panel, usage = normalize.annual_panel(facts, c["GICS Sub-Industry"])
        panel = panel.dropna(subset=["net_income"]) if len(panel) else panel
        if len(panel) < metrics.MIN_YEARS or panel.index.max() < 2024:
            coverage.append({**base, "status": f"insufficient history ({len(panel)} yrs)"})
            continue
        res, yr = metrics.evaluate_company(panel, fetch.fetch_prices(c.Symbol))
        res.update(base)
        res["group"] = "financials" if c["GICS Sub-Industry"] in FINANCIAL_SUBINDUSTRIES else "main"
        rows.append(res)
        yearly.append(yr.assign(symbol=c.Symbol).reset_index())
        coverage.append({**base, "status": "ok", "years": len(panel),
                         **{f"tags_{k}": "|".join(sorted(v)) for k, v in usage.items()}})

    df = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    pd.concat(yearly).to_csv(OUT / "yearly_metrics.csv", index=False)
    pd.DataFrame(coverage).to_csv(OUT / "data_coverage.csv", index=False)

    tiebreak = {"roic_median": True, "roe_median": True, "gross_margin_median": True,
                "debt_to_earnings_median": False, "sga_to_gross_profit_median": False,
                "capex_to_net_income_median": False, "retained_earnings_test_ratio": True}
    ranked = {}
    for group, mlist in (("main", metrics.CORE_METRICS), ("financials", FINANCIAL_METRICS)):
        g = df[df.group == group].copy()
        sc = g.apply(lambda r: score(r, mlist), axis=1)
        g["passed"] = [s[0] for s in sc]
        g["evaluated"] = [s[1] for s in sc]
        g["pass_rate"] = g["passed"] / g["evaluated"].replace(0, np.nan)
        g["quality"] = quality(g, {k: v for k, v in tiebreak.items()
                                   if k.rsplit("_", 1)[0] in mlist or k.startswith(tuple(mlist))})
        # Tests that can't be computed (the company uses a custom XBRL tag, or the line
        # item doesn't exist for its business) get half credit: a 6/6 company ranks
        # between 6/7 and 7/7, and more evidence breaks ties. Needs 5 of 7 tests
        # computable to be ranked (2 of 3 for financials).
        g["score"] = g["passed"] + 0.5 * (len(mlist) - g["evaluated"])
        min_eval = 5 if group == "main" else 2
        g["rankable"] = g["evaluated"] >= min_eval
        g = g.sort_values(["rankable", "score", "evaluated", "quality"], ascending=False)
        g.insert(0, "rank", range(1, len(g) + 1))
        ranked[group] = g
        g.to_csv(OUT / f"ranked_{group}.csv", index=False)

    write_report(ranked, args.top, len(uni), pd.DataFrame(coverage))


def fmt_pct(x):
    return "" if pd.isna(x) else f"{x:.0%}"


def fmt_x(x):
    return "" if pd.isna(x) or np.isinf(x) else f"{x:.1f}x"


def mark(v):
    return "✓" if v is True else ("✗" if v is False else "n/a")


def write_report(ranked: dict, top: int, n_universe: int, coverage: pd.DataFrame) -> None:
    m = ranked["main"]
    lines = ["# Phase 1 results: Buffett screener on the S&P 500", ""]
    ok = (coverage.status == "ok").sum()
    lines.append(f"Universe: {n_universe} current S&P 500 members; {ok} had enough SEC XBRL history. "
                 f"Main group {len(m)}, financials group {len(ranked['financials'])}.")
    lines += ["", f"## Top {top} compounders (main group)", "",
              "| # | Ticker | Name | Passed | ROIC | ROE | Debt/NI | Gross margin | SG&A/GP | CapEx/NI | $1 test |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in m.head(top).iterrows():
        lines.append(
            f"| {r['rank']} | {r.symbol} | {r['name']} | {r.passed}/{r.evaluated} | "
            f"{fmt_pct(r.roic_median)} {mark(r.roic_pass)} | {fmt_pct(r.roe_median)} {mark(r.roe_pass)} | "
            f"{fmt_x(r.debt_to_earnings_median)} {mark(r.debt_to_earnings_pass)} | "
            f"{fmt_pct(r.gross_margin_median)} {mark(r.gross_margin_pass)} | "
            f"{fmt_pct(r.sga_to_gross_profit_median)} {mark(r.sga_to_gross_profit_pass)} | "
            f"{fmt_pct(r.capex_to_net_income_median)} {mark(r.capex_to_net_income_pass)} | "
            f"{fmt_x(r.retained_earnings_test_ratio)} {mark(r.retained_earnings_test_pass)} |")
    lines += ["", "## Sanity check: known Buffett-style businesses", "",
              "| Ticker | Group | Rank | Passed | Failed tests |", "|---|---|---|---|---|"]
    allr = pd.concat(ranked.values())
    for sym in CHECK_NAMES:
        r = allr[allr.symbol == sym]
        if r.empty:
            lines.append(f"| {sym} | | not ranked | | |")
            continue
        r = r.iloc[0]
        mlist = metrics.CORE_METRICS if r.group == "main" else FINANCIAL_METRICS
        failed = [x for x in mlist if r.get(f"{x}_pass") is False]
        na = [x for x in mlist if r.get(f"{x}_pass") not in (True, False)]
        txt = ", ".join(failed) + (f" (n/a: {', '.join(na)})" if na else "")
        lines.append(f"| {sym} | {r.group} | {r['rank']} of {len(ranked[r.group])} | {r.passed}/{r.evaluated} | {txt} |")
    f = ranked["financials"]
    lines += ["", "## Top 10 financials (ROE, debt, $1 test only)", "",
              "| # | Ticker | Name | Passed | ROE | $1 test |", "|---|---|---|---|---|---|"]
    for _, r in f.head(10).iterrows():
        lines.append(f"| {r['rank']} | {r.symbol} | {r['name']} | {r.passed}/{r.evaluated} | "
                     f"{fmt_pct(r.roe_median)} | {fmt_x(r.retained_earnings_test_ratio)} {mark(r.retained_earnings_test_pass)} |")
    (OUT / "phase1_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
