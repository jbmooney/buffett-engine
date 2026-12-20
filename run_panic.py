"""Panic-buyer tests (Jonathan, 20 Dec 2026: "how can the Engine learn patience?").

Patience as rules: buy only when others are scared or forced to sell.

1. Market-wide (SPY from 1993 via Yahoo, T-bill yield ^IRX): hold T-bills; when SPY closes 15% / 20% / 25% / 30%
   below its prior high, buy SPY and hold 2 years, then back to T-bills (re-entering at the next trigger).
   Compared with always holding SPY and always holding T-bills. Monthly steps, no costs (one ETF trade).
2. Single names (Sharadar large-cap panel, 2017-07 to 2025-11, monthly): a company in the top half of its month
   by quality (mean percentile of gross profit/assets and return on assets) whose price fell 30%+ over the
   last 3 months. Split by why: "market panic" = SPY also fell 10%+ over those 3 months; "company-specific" =
   SPY did not. Buy at the month's date, hold 12 months (panel's fwd_12m, delistings settled), 1% round trip,
   vs SPY over the same 12 months. Rule thresholds were set before looking; train 2017-20 and sealed 2021-25
   are reported separately, with medians and the result without the 5 best names.

  python run_panic.py   # writes results/panic_buyer.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_pattern_search as ps
import run_sharadar_backtest as b
from run_paper import daily

OUT = b.RESULTS / "panic_buyer.md"


def market_test() -> list[str]:
    spy = daily("SPY", "1993-01-01")["adjclose"]
    irx = daily("^IRX", "1993-01-01")["close"]
    m = spy.resample("ME").last().dropna()
    bill = (irx.resample("ME").mean().reindex(m.index).ffill() / 100 / 12)
    r_spy = m.pct_change().dropna()
    r_bill = bill.shift(1).reindex(r_spy.index).fillna(0)
    dd = m / m.cummax() - 1
    L = ["## 1. Market-wide: T-bills, buy SPY after a fall, hold 2 years", "",
         f"Monthly, {r_spy.index[0]:%b %Y} to {r_spy.index[-1]:%b %Y}. Trigger checked at month-end.", "",
         "| Rule | Growth per year | Worst drop | Months in SPY | Entries |", "|---|---|---|---|---|"]

    def stats(r):
        v = (1 + r).cumprod()
        return v.iloc[-1] ** (12 / len(r)) - 1, (v / v.cummax() - 1).min()

    rows = []
    for x in (0.15, 0.20, 0.25, 0.30):
        inside, until, entries, rets = False, None, [], []
        for t in r_spy.index:
            prev = m.index[m.index.get_loc(t) - 1]
            if not inside and dd.loc[prev] <= -x:
                inside, until = True, prev + pd.DateOffset(years=2)
                entries.append(prev)
            rets.append(r_spy.loc[t] if inside else r_bill.loc[t])
            if inside and t >= until:
                inside = False
        r = pd.Series(rets, index=r_spy.index)
        g, d = stats(r)
        rows.append((f"Buy after a {x:.0%} fall", g, d, int(sum(1 for t in r_spy.index if r.loc[t] == r_spy.loc[t])),
                     ", ".join(f"{e:%Y-%m}" for e in entries)))
    for name, g, d, n, e in rows:
        L.append(f"| {name} | {g:+.1%} | {d:.0%} | {n} of {len(r_spy)} | {e} |")
    g, d = stats(r_spy)
    L.append(f"| Always SPY | {g:+.1%} | {d:.0%} | all | |")
    g, d = stats(r_bill)
    L.append(f"| Always T-bills | {g:+.1%} | {d:.0%} | none | |")
    # same idea as a top-up: always SPY at 60%, go to 100% after a 20% fall for 2 years
    return L + [""]


def single_names() -> list[str]:
    F = pd.read_parquet(ps.LARGE_CACHE)
    data = b.load()
    adj = data["adj"]
    spy = b.yahoo("SPY")
    R = ps.ranks(F, ["gross_profit_to_assets", "return_on_assets"])
    F["quality"] = (R["gross_profit_to_assets"].fillna(0.5) + R["return_on_assets"].fillna(0.5)) / 2
    rows = []
    for d, g in F.groupby("date"):
        t = adj.index[adj.index.searchsorted(d) - 1]            # last close before the formation date
        t3 = adj.index[adj.index.searchsorted(d - pd.DateOffset(months=3)) - 1]
        px = adj.loc[t]
        past = px / adj.loc[t3] - 1
        s3 = spy.asof(t) / spy.asof(t3) - 1
        s12 = spy.asof(d + pd.DateOffset(months=12)) / spy.asof(d) - 1
        if d + pd.DateOffset(months=12) > spy.index[-1]:
            continue
        q = g[g["quality"] >= g["quality"].median()]
        for x in q.itertuples():
            p3 = past.get(x.ticker, np.nan)
            if np.isfinite(p3) and p3 <= -0.30 and np.isfinite(x.fwd_12m):
                rows.append({"date": d, "ticker": x.ticker, "drop3m": p3, "spy3m": s3,
                             "low_debt": bool(x.debt_to_assets <= g["debt_to_assets"].median()),
                             "not_dear": bool(x.earnings_yield >= g["earnings_yield"].median()),
                             "ret": x.fwd_12m - 0.01, "spy12": s12,
                             "kind": "market panic" if s3 <= -0.10 else "company-specific"})
    E = pd.DataFrame(rows)
    E["excess"] = E["ret"] - E["spy12"]
    # one event per name per 6 months (the same fall shows up in consecutive months)
    E = E.sort_values("date")
    keep, last = [], {}
    for i, r in E.iterrows():
        if r["ticker"] in last and r["date"] < last[r["ticker"]] + pd.DateOffset(months=6):
            continue
        last[r["ticker"]] = r["date"]
        keep.append(i)
    E = E.loc[keep]
    E.to_csv(b.RESULTS / "panic_buyer_events.csv", index=False)
    L = ["## 2. Single names: quality large caps down 30%+ in 3 months", "",
         "Top half by quality in the large-cap panel ($10B+ style universe, ~600 names a month). "
         "First qualifying month per name per 6 months. 12-month hold, 1% round trip, vs SPY over the same 12 months.", "",
         "| Why it fell | Years | Events | Mean 12m | Median 12m | SPY same windows | Mean vs SPY | Share beating SPY | Mean without best 5 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for kind in ("market panic", "company-specific"):
        for lab, lo, hi in (("2017-20 (train)", "2017", "2020-12-31"), ("2021-25 (sealed)", "2021", "2025-12-31"),
                            ("all", "2017", "2025-12-31")):
            S = E[(E["kind"] == kind) & (E["date"] >= lo) & (E["date"] <= hi)]
            if S.empty:
                L.append(f"| {kind} | {lab} | 0 | | | | | | |")
                continue
            wo = S.nsmallest(max(len(S) - 5, 0), "ret")["ret"].mean() if len(S) > 5 else np.nan
            L.append(f"| {kind} | {lab} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | "
                     f"{S['spy12'].mean():+.1%} | {S['excess'].mean():+.1%} | {(S['excess'] > 0).mean():.0%} | {wo:+.1%} |")
    L += ["", "Market-panic events split by balance sheet (debt/assets vs the month's median) and price "
          "(earnings yield vs the month's median, measured at the panic month; Jonathan 20 Dec: are the fundamentals unchanged?):", "",
          "| Variant | Years | Events | Mean 12m | Median 12m | Mean vs SPY | Share beating SPY |", "|---|---|---|---|---|---|---|"]
    M = E[E["kind"] == "market panic"]
    for lab, mask in (("all", M.index == M.index), ("low debt", M["low_debt"]), ("high debt", ~M["low_debt"]),
                      ("not dear", M["not_dear"]), ("dear", ~M["not_dear"]), ("low debt and not dear", M["low_debt"] & M["not_dear"])):
        for yl, lo, hi in (("2017-20", "2017", "2020-12-31"), ("2021-25", "2021", "2025-12-31")):
            S = M[mask & (M["date"] >= lo) & (M["date"] <= hi)]
            if S.empty:
                L.append(f"| {lab} | {yl} | 0 | | | | |")
                continue
            L.append(f"| {lab} | {yl} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | "
                     f"{S['excess'].mean():+.1%} | {(S['excess'] > 0).mean():.0%} |")
    L += ["", "Events by month (market panic):", ""]
    mp = E[E["kind"] == "market panic"].groupby(E["date"].dt.strftime("%Y-%m")).agg(n=("ret", "size"), mean=("ret", "mean"),
                                                                                    spy=("spy12", "mean"))
    L += ["| Month | Events | Mean 12m | SPY 12m |", "|---|---|---|---|"]
    L += [f"| {i} | {r.n} | {r['mean']:+.1%} | {r.spy:+.1%} |" for i, r in mp.iterrows()]
    return L + [""]


def main() -> None:
    L = ["# Panic-buyer tests (patience as rules)", "", __doc__.split("\n\n")[1], ""]
    L += market_test()
    L += single_names()
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
