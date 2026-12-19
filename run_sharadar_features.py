"""Which features of a Partnership candidate predicted its next 12 months? (Sharadar, 2017-2026)

Monthly, take the Partnership candidate list as run_sharadar_backtest.screen builds it (point-in-time
facts, survivorship-free prices), record each candidate's features and its forward 12-month return,
then compare the best and worst fifth of each feature within each month. Also scores the combined
ordering used by run_partnership.trap_score. Writes results/sharadar_features.md.

    python run_sharadar_features.py            # rebuild (several minutes)
    python run_sharadar_features.py --cached   # reuse ~/.cache/sharadar/features.parquet
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

CACHE = Path.home() / ".cache" / "sharadar" / "features.parquet"
OUT = Path(__file__).parent / "results" / "sharadar_features.md"


def build() -> pd.DataFrame:
    data = b.load()
    adj = data["adj"]
    rows = []
    for d in pd.date_range("2017-01-01", "2025-11-01", freq="MS"):
        t0 = adj.index[adj.index.searchsorted(d, side="right")]
        sc = b.screen(b.facts(data["sf"], d), data["raw"].loc[t0].dropna(), data["dv30"].loc[t0],
                      data["unadj"].loc[t0])
        sc = sc[sc.candidate]
        fw = b.forward(adj, data["actions"], sc.index, d, 12)
        if fw.empty:
            continue
        prev = adj.loc[: t0 - pd.Timedelta(days=365)]
        past = (adj.loc[t0, sc.index] / prev.iloc[-1][sc.index] - 1) if len(prev) else np.nan
        f = pd.DataFrame({
            "fwd": fw, "p_ncav": sc.p_ncav, "pb": sc.mcap / sc.equity, "ocf_yield": sc.ocf / sc.mcap,
            "buyback_yield": -sc.net_issuance / sc.mcap, "div_yield": sc.dividends / sc.mcap,
            "dilution": sc.shares / sc.shares_2y - 1, "mcap": sc.mcap, "liquidity": sc.dollar_volume,
            "past12m": past, "flagged": sc.flagged.astype(float),
            "cash_to_mcap": (sc.cashneq.fillna(0) + sc.investmentsc.fillna(0)) / sc.mcap,
            "debt_to_mcap": sc.debtc.fillna(0) / sc.mcap})
        f["date"] = d
        rows.append(f.dropna(subset=["fwd"]))
    return pd.concat(rows)


def scores(F: pd.DataFrame) -> pd.DataFrame:
    g = F.groupby("date")
    r = lambda s: g[s].rank(pct=True) if isinstance(s, str) else s.groupby(F.date).rank(pct=True)
    live = (r("mcap") + r(-F.dilution).fillna(0.5) + r(F.buyback_yield.clip(lower=0)).fillna(0.5)
            - F.flagged.fillna(0))
    return F.assign(trap_score=live, trap_score_momentum=live + r("past12m").fillna(0.5),
                    cheapness=-F.p_ncav)


def compare(F: pd.DataFrame, c: str) -> dict:
    g = F.dropna(subset=[c]).copy()
    if c == "flagged":
        hi, lo, wins, label = g[g[c] == 0].fwd, g[g[c] == 1].fwd, None, "not flagged vs flagged"
    else:
        g["q"] = g.groupby("date")[c].transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False))
        hi, lo = g[g.q == 4].fwd, g[g.q == 0].fwd
        yr = g.assign(y=g.date.dt.year).groupby("y")
        wins = sum(x[x.q == 4].fwd.median() > x[x.q == 0].fwd.median() for _, x in yr)
        label = "top vs bottom fifth"
    return {"feature": c, "compare": label, "years_top_ahead": "" if wins is None else f"{wins}/9",
            "median_top": hi.median(), "median_bottom": lo.median(), "mean_top": hi.mean(),
            "mean_bottom": lo.mean(), "lost30_top": (hi <= -0.3).mean(), "lost30_bottom": (lo <= -0.3).mean()}


def main():
    if "--cached" in sys.argv and CACHE.exists():
        F = pd.read_parquet(CACHE)
    else:
        F = build()
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        F.to_parquet(CACHE)
    F = scores(F)
    feats = [c for c in F.columns if c not in ("fwd", "date")]
    t = pd.DataFrame([compare(F, c) for c in feats])
    pct = lambda x: f"{x:+.1%}"
    lines = [
        "# What predicted a Partnership candidate's next 12 months (Sharadar 2017-2026)", "",
        f"{len(F):,} candidate-months, monthly 2017-01 to 2025-11, survivorship-free (delisted names "
        "valued at the acquisition price, or half the last trade for other delistings). Within each "
        "month the candidates are split into fifths by the feature; the table compares the top fifth "
        "with the bottom fifth. Medians matter most: means are pulled up by a few multi-baggers.", "",
        "| Feature | Comparison | Top ahead (years) | Median top | Median bottom | Mean top | Mean bottom "
        "| Lost >30% top | Lost >30% bottom |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in t.iterrows():
        lines.append(f"| {r.feature} | {r["compare"]} | {r.years_top_ahead} | {pct(r.median_top)} | "
                     f"{pct(r.median_bottom)} | {pct(r.mean_top)} | {pct(r.mean_bottom)} | "
                     f"{r.lost30_top:.0%} | {r.lost30_bottom:.0%} |")
    lines += ["", "## Reading", "",
              "- `trap_score` is the live ordering in run_partnership.py: size + low dilution + "
              "buybacks, minus one for a code flag. It decides which kill-filter survivors the analyst "
              "reads first (only the first MAX_ANALYST are read). Adopted before launch, v1.1.",
              "- `trap_score_momentum` adds the past 12-month return. It splits a little better but is "
              "not used: momentum is a different philosophy, and a rule change would go through a "
              "shadow sleeve first.",
              "- `cheapness` (lowest price to NCAV first, the old ordering) has the highest mean but "
              "the worst median: lottery tickets.",
              "- These are within-candidate rankings, not a strategy return. The AI reads sit on top."]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
