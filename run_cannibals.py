"""The "cheap cannibals" rule on every US company over $10B, as an outside AI proposed it (19 Dec 2026).

Its case was six hand-picked winners (STLD, AAPL, PGR, NUE, AZO, BRK.B) chosen in 2026. The fair test writes the
rule down and takes everything it picks, point in time, failures included:
  - cheap on earnings: trailing P/E between 0 and 15 (earnings yield > 6.7%)
  - strong balance sheet: debt under 35% of assets
  - a cannibal: share count down at least 2% over the last two years
Equal weight, everything that qualifies, rebuilt each month (12-month holds) and each January (calendar years),
0.5% a side trading cost. Benchmarks: SPY, and the equal-weight average of all companies over $10B.
Needs ~/.cache/sharadar/patterns_large.parquet (run_pattern_search.build(large=True)).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_pattern_search as ps
import run_sharadar_backtest as b

OUT = b.RESULTS / "cannibals.md"
COST = 2 * 0.005


def rule(F: pd.DataFrame) -> pd.Series:
    return (F["earnings_yield"] > 1 / 15) & (F["debt_to_assets"] < 0.35) & (F["dilution_2y"] <= -0.02)


def main() -> None:
    F = pd.read_parquet(ps.LARGE_CACHE)
    F = F[F["date"] >= "2019-01-01"]   # two years of share history needed (Sharadar data from 2016)
    F["pick"] = rule(F)
    spy, rsp = b.yahoo("SPY"), b.yahoo("RSP")
    fwd = lambda px, d: px.asof(d + pd.DateOffset(months=12)) / px.asof(d) - 1
    m = F.groupby("date").apply(lambda g: pd.Series({
        "n": int(g["pick"].sum()), "rule": g.loc[g["pick"], "fwd_12m"].mean() - COST,
        "all_big": g["fwd_12m"].mean()}))
    m["spy"] = [fwd(spy, d) for d in m.index]
    m["rsp"] = [fwd(rsp, d) for d in m.index]
    jan = m[m.index.month == 1]
    cg = lambda s: np.prod(1 + s) ** (1 / len(s)) - 1
    L = ["# The \"cheap cannibals\" rule on every US company over $10B (Sharadar, no hindsight)", "",
         "Rule: trailing P/E 0-15, debt < 35% of assets, share count down >= 2% over two years. Everything that "
         "qualifies, equal weight, 12-month hold, 0.5% a side. Delisted names count.", "",
         "| Start (January) | Stocks picked | Rule | All $10B+ companies (equal weight) | SPY | Equal-weight S&P 500 (RSP) | Picks |",
         "|---|---|---|---|---|---|---|"]
    for d, r in jan.iterrows():
        g = F[(F["date"] == d) & F["pick"]].sort_values("fwd_12m", ascending=False)
        names = ", ".join(f"{t} {x:+.0%}" for t, x in zip(g["ticker"].head(4), g["fwd_12m"].head(4)))
        worst = ", ".join(f"{t} {x:+.0%}" for t, x in zip(g["ticker"].tail(3), g["fwd_12m"].tail(3)))
        L.append(f"| {d:%Y} | {int(r.n)} | {r.rule:+.1%} | {r.all_big:+.1%} | {r.spy:+.1%} | {r.rsp:+.1%} "
                 f"| best: {names}; worst: {worst} |")
    L += ["", f"January starts 2019-2025, compound a year: rule {cg(jan['rule']):+.1%}, all $10B+ {cg(jan['all_big']):+.1%}, "
              f"SPY {cg(jan['spy']):+.1%}, equal-weight S&P {cg(jan['rsp']):+.1%}.",
          f"Every monthly start 2019-01 to 2025-11 (overlapping 12-month holds): rule {m['rule'].mean():+.1%}, "
          f"SPY {m['spy'].mean():+.1%}; rule ahead of SPY in {(m['rule'] > m['spy']).mean():.0%} of months; "
          f"average {m['n'].mean():.0f} stocks qualify.", ""]
    hits = F[F["ticker"].isin(["STLD", "AAPL", "PGR", "NUE", "AZO", "BRK.B"]) & (F["date"].dt.month == 1)]
    L += ["Did the six hand-picked winners pass the rule? (January of each year)", "",
          "| Ticker | Years passed |", "|---|---|"]
    for t, g in hits.groupby("ticker"):
        L.append(f"| {t} | {', '.join(str(d.year) for d in g.loc[g['pick'], 'date']) or 'none'} |")
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
