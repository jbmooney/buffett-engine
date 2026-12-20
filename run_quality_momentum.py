"""Quality plus momentum on big companies (outside-AI idea, 19 Dec 2026): could a rule written in 2016
have beaten SPY 2017-2025 by owning high-quality large caps that were also going up?

No search: the rules are textbook factor definitions fixed before looking (gross profit / assets and
return on assets for quality, 12-1 month return for momentum). Universe: every US company over $10B,
financials included (run_pattern_search.build(large=True)). Top 30 each month, equal weight, held 12
months, round-trip costs; also 50 and cap-weighted versions.

    python run_quality_momentum.py    # writes results/quality_momentum.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_pattern_search as ps
import run_sharadar_backtest as b

OUT = b.RESULTS / "quality_momentum.md"
PERIODS = {"2017-07 to 2020-12": ("2017-07-01", "2020-12-01"), "2021-01 to 2025-11": ("2021-01-01", "2025-11-01"),
           "All 2017-07 to 2025-11": ("2017-07-01", "2025-11-01")}


def main():
    F = pd.read_parquet(ps.LARGE_CACHE)
    R = ps.ranks(F, ["gross_profit_to_assets", "return_on_assets", "momentum_12_1", "volatility"])
    quality = (R["gross_profit_to_assets"].fillna(0.5) + R["return_on_assets"].fillna(0.5)) / 2
    mom = R["momentum_12_1"]
    rules = {"Quality (gross profit/assets + ROA)": quality, "Momentum (12-1 month)": mom,
             "Quality + momentum, equal mix": (quality + mom.fillna(0.5)) / 2,
             "Quality + momentum + low volatility": (quality + mom.fillna(0.5) + 1 - R["volatility"].fillna(0.5)) / 3}
    spy = b.yahoo("SPY")
    spy12 = pd.Series({d: float(spy.asof(d + pd.DateOffset(months=12)) / spy.asof(d) - 1) for d in F["date"].unique()})
    L = ["# Quality plus momentum on US companies over $10B (Sharadar, no search)", "", __doc__.split("\n\n")[1], "",
         "| Rule | Period | Top 30 | Top 50 | Top 30 cap-weighted | All $10B+ equal weight | SPY | Months ahead of SPY (top 30) |",
         "|---|---|---|---|---|---|---|---|"]
    cost = 2 * 0.005
    for name, sc in rules.items():
        G = F.assign(score=sc).dropna(subset=["score", "fwd_12m"])
        for pl, (lo, hi) in PERIODS.items():
            H = G[G["date"].between(lo, hi)]
            t30 = H.sort_values("score", ascending=False).groupby("date").head(30)
            t50 = H.sort_values("score", ascending=False).groupby("date").head(50)
            m30 = t30.groupby("date")["fwd_12m"].mean() - cost
            m50 = t50.groupby("date")["fwd_12m"].mean() - cost
            cw = t30.assign(w=np.exp(t30["size"])).groupby("date").apply(
                lambda x: np.average(x["fwd_12m"], weights=x["w"])) - cost
            ew = H.groupby("date")["fwd_12m"].mean()
            s = spy12.reindex(m30.index)
            L.append(f"| {name} | {pl} | {m30.mean():+.1%} | {m50.mean():+.1%} | {cw.mean():+.1%} | {ew.mean():+.1%} | "
                     f"{s.mean():+.1%} | {(m30 > s).mean():.0%} |")
    L += ["", "Averages of monthly cohorts with overlapping 12-month holds (not compound yearly returns)."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
