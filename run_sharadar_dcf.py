"""Backlog items 15 and 24: do the proposed owner-earnings DCF fixes find better bargains?

Sharadar (survivorship-free). Annual figures start with fiscal 2016 and the DCF needs six years, so
values exist from spring 2022: monthly dates Apr 2022 - Dec 2025, next 12 months each, non-financial
US companies worth >= $5B (roughly the S&P 500 and the larger mid caps). Each variant changes one
thing in buffett/valuation.value_at:

  live           NI + D&A - min(capex, D&A), 3-yr average base, growth = min(revenue, OE CAGR) in 0-10%
  sbc            owner earnings minus stock-based pay (item 15)
  greenwald      maintenance capex = capex - (PP&E / sales) x sales growth (item 24, Greenwald)
  neg_growth     growth may go to -5% (item 15)
  midcycle       valuation.value_at(normalized=True) (item 15)
  all            sbc + greenwald + neg_growth + midcycle

For each, compare the "buy zone" (price <= 75% of value, the wide-moat margin) and the cheapest fifth
by price/value with the whole universe. Writes results/sharadar_dcf.md.
"""
from pathlib import Path

import numpy as np
import pandas as pd

import run_sharadar_backtest as b
from buffett import valuation as val

OUT = Path(__file__).parent / "results" / "sharadar_dcf.md"
MIN_MCAP = 5e9
FIN = {"Financial Services", "Real Estate"}
VARIANTS = {"live": {}, "sbc": {"sbc": True}, "greenwald": {"greenwald": True}, "neg_growth": {"neg": True},
            "midcycle": {"mid": True}, "all": {"sbc": True, "greenwald": True, "neg": True, "mid": True}}


def annual() -> pd.DataFrame:
    cols = ["ticker", "dimension", "datekey", "calendardate", "netinccmn", "depamor", "capex", "revenue",
            "sbcomp", "ppnenet", "cashneq", "investmentsc", "debt"]
    a = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols, filters=[("dimension", "==", "ARY")])
    a["datekey"] = pd.to_datetime(a["datekey"])
    a["calendardate"] = pd.to_datetime(a["calendardate"])
    return a.rename(columns={"netinccmn": "net_income", "depamor": "depreciation", "cashneq": "cash_only",
                             "debt": "total_debt"}).assign(capex=lambda x: -x["capex"])


def value(p: pd.DataFrame, sbc=False, greenwald=False, neg=False, mid=False) -> float:
    p = p.tail(val.YEARS).copy()
    p["cash"] = p["cash_only"].fillna(0) + p["investmentsc"].fillna(0)
    if greenwald:
        ratio = (p["ppnenet"] / p["revenue"]).rolling(3, min_periods=1).mean()
        growth_capex = (ratio * p["revenue"].diff()).clip(lower=0).fillna(0)
        maint = (p["capex"] - growth_capex).clip(lower=0)
        oe = p["net_income"] + p["depreciation"].fillna(0) - maint.fillna(p["capex"])
    else:
        oe = val.owner_earnings(p)
    if sbc:
        oe = oe - p["sbcomp"].fillna(0)
    base = oe.tail(val.BASE_YEARS).mean()
    if mid:
        margin = (oe / p["revenue"]).dropna()
        if len(margin) >= 5:
            base = min(base, float(margin.median()) * p["revenue"].tail(val.BASE_YEARS).mean())
    g = val.growth_estimate(p, oe)
    if neg and not np.isnan(g) and g == 0.0:
        # growth_estimate clips at 0; recompute the raw figure and allow down to -5%
        span = min(len(p) - val.BASE_YEARS, 7)
        g_rev = val._cagr(p["revenue"].iloc[-span - 1], p["revenue"].iloc[-1], span)
        g_oe = val._cagr(oe.iloc[-span - val.BASE_YEARS:-span].mean(), oe.tail(val.BASE_YEARS).mean(), span)
        raw = np.nanmin([g_rev, g_oe]) if not (np.isnan(g_rev) and np.isnan(g_oe)) else 0.0
        g = float(np.clip(raw, -0.05, val.GROWTH_CAP))
    ev = val.dcf(base, g, val.HURDLE)
    last = p.iloc[-1]
    return ev + last["cash"] - (last["total_debt"] if pd.notna(last["total_debt"]) else 0)


def main():
    data = b.load()
    adj, raw = data["adj"], data["raw"]
    tick = data["tickers"]
    ok = set(tick.index[~tick["sector"].isin(FIN)])
    a = annual()
    a = a[a["ticker"].isin(ok)]
    rows = []
    for d in pd.date_range("2022-04-01", "2025-12-01", freq="MS"):
        t0 = adj.index[adj.index.searchsorted(d, side="right")]
        f = b.facts(data["sf"], d)
        f = f[~f.index.duplicated() & f.index.isin(ok)]
        mcap = (raw.loc[t0].reindex(f.index) * b.shares_used(f)).dropna()
        mcap = mcap[mcap >= MIN_MCAP]
        hist = a[(a["datekey"] < d) & a["ticker"].isin(mcap.index)].sort_values("calendardate")
        hist = hist.drop_duplicates(["ticker", "calendardate"], keep="last")
        fw = b.forward(adj, data["actions"], mcap.index, d, 12)
        for s, p in hist.groupby("ticker"):
            if len(p) < 6 or s not in fw.index:
                continue
            r = {"date": d, "ticker": s, "fwd": fw[s], "mcap": mcap[s]}
            for k, kw in VARIANTS.items():
                v = value(p.set_index("calendardate"), **kw)
                r[k] = mcap[s] / v if v > 0 else np.nan     # price / value
            rows.append(r)
        print(d.date(), len(rows), flush=True)
    F = pd.DataFrame(rows)
    F.to_parquet(b.DATA / "dcf_variants.parquet")
    uni = F.fwd
    lines = ["# Owner-earnings DCF fixes on Sharadar (backlog items 15 and 24)", "",
             f"{len(F):,} company-months, {F.ticker.nunique()} companies, monthly Apr 2022 - Dec 2025, next 12 "
             f"months. Universe median {uni.median():+.1%}, mean {uni.mean():+.1%}, lost >30% {(uni <= -0.3).mean():.0%}.",
             "", "| Variant | Valued (>0) | In buy zone | Buy zone median | Buy zone mean | Buy zone lost >30% "
             "| Cheapest fifth median | Dearest fifth median | Cheapest fifth ahead (years) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for k in VARIANTS:
        g = F.dropna(subset=[k]).copy()
        bz = g[g[k] <= 0.75].fwd
        g["q"] = g.groupby("date")[k].transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False))
        yr = g.assign(y=g.date.dt.year).groupby("y")
        wins = sum(x[x.q == 0].fwd.median() > x[x.q == 4].fwd.median() for _, x in yr)
        lines.append(f"| {k} | {len(g) / len(F):.0%} | {len(bz) / len(F):.1%} | {bz.median():+.1%} | {bz.mean():+.1%} "
                     f"| {(bz <= -0.3).mean():.0%} | {g[g.q == 0].fwd.median():+.1%} | {g[g.q == 4].fwd.median():+.1%} "
                     f"| {wins}/{g.date.dt.year.nunique()} |")
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
