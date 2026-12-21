"""Backlog item 30, the melting ice cube: should a general be sold early when its asset cushion shrinks?

Two tests on Sharadar 2017-2026 (survivorship-free):
1. Mechanical fund (run_sharadar_backtest.fund) with the sell target frozen at entry (live rule), sold
   when haircut NCAV per share falls 15% or 25% since entry, or re-targeted to the latest NCAV monthly.
2. Funnel: among all near-generals each month, does a fall in NCAV per share over the past 6 months
   predict a worse next 12 months? (Much bigger sample than the fund's ~35 closed trades.)
Writes results/sharadar_cushion.md.
"""
from pathlib import Path

import pandas as pd

import run_sharadar_backtest as b

OUT = Path(__file__).parent / "results" / "sharadar_cushion.md"
VARIANTS = [("Frozen target (live rule)", {}), ("Sell if cushion falls 15%", {"cushion": "sell", "drop": 0.15}),
            ("Sell if cushion falls 25%", {"cushion": "sell", "drop": 0.25}),
            ("Re-target to latest NCAV", {"cushion": "retarget"})]


def funnel_change(data: dict) -> pd.DataFrame:
    adj, rows = data["adj"], []
    for d in pd.date_range("2017-01-01", "2025-11-01", freq="MS"):
        t0 = adj.index[adj.index.searchsorted(d, side="right")]
        sc = b.screen(b.facts(data["sf"], d), data["raw"].loc[t0].dropna(), data["dv30"].loc[t0],
                      data["unadj"].loc[t0])
        sc = sc[sc.near_general & ~sc.index.duplicated()]
        f6 = b.facts(data["sf"], d - pd.Timedelta(days=183))
        f6 = f6[f6.index.isin(sc.index) & ~f6.index.duplicated()]
        old = (b.haircut_ncav(f6) / b.shares_used(f6)).reindex(sc.index)
        chg = (sc.adj_ncav_ps / old - 1).where(old > 0)
        fw = b.forward(adj, data["actions"], sc.index, d, 12)
        rows.append(pd.DataFrame({"fwd": fw, "chg": chg, "date": d}).dropna())
    return pd.concat(rows).reset_index(drop=True)


def main():
    data = b.load()
    dates = pd.date_range(b.START, b.END, freq="MS")
    bil = b.yahoo("BIL")
    lines = ["# Sell early when the asset cushion shrinks? (backlog item 30, Sharadar 2017-2026)", "",
             "## 1. Mechanical strict-Graham generals, four sell rules", "",
             "| Sell rule | CAGR | Max drawdown | Closed | Hit rate | Avg return | Lost >30% | Cushion sells |",
             "|---|---|---|---|---|---|---|---|"]
    for name, kw in VARIANTS:
        nav, tr = b.fund(data, dates, bil, **kw)
        se = tr[tr.side == "sell"]
        lines.append(f"| {name} | {b.cagr(nav):+.1%} | {b.maxdd(nav):.0%} | {len(se)} | {(se['return'] > 0).mean():.0%} "
                     f"| {se['return'].mean():+.1%} | {(se['return'] <= -0.3).mean():.0%} "
                     f"| {se.reason.str.startswith('cushion').sum()} |")
    F = funnel_change(data)
    lines += ["", f"## 2. All near-generals, {len(F):,} stock-months: NCAV per share change over the prior 6 months",
              "", "| NCAV per share, last 6 months | Stock-months | Median next 12m | Mean | Lost >30% |",
              "|---|---|---|---|---|"]
    for lab, m in [("Fell more than 15%", F.chg < -0.15), ("Fell 0-15%", F.chg.between(-0.15, 0)), ("Grew", F.chg > 0)]:
        g = F[m].fwd
        lines.append(f"| {lab} | {len(g):,} | {g.median():+.1%} | {g.mean():+.1%} | {(g <= -0.3).mean():.0%} |")
    F["y"] = F.date.dt.year
    worse = F.groupby("y").apply(lambda x: x[x.chg < -0.15].fwd.median() < x[x.chg > 0].fwd.median()).sum()
    lines += ["", f"Shrinking-cushion names did worse than growing ones in {worse} of {F.y.nunique()} years.", "",
              "## Reading", "",
              "- A shrinking cushion on its own does not predict a worse year among cheap stocks (test 2), so a "
              "hard 'sell on shrink' rule is not supported. The 15% version's small gain in test 1 is within noise "
              "(and the 25% version lost).",
              "- Re-targeting to the latest NCAV each month did best in test 1: sells sooner when value melts, "
              "holds longer when it grows (the same idea as item 35, let winners run). ~37 trades, so it is a "
              "candidate for a shadow sleeve, not a rule change."]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
