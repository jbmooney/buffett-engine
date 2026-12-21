"""Forced / mechanical selling (nightly queue item (a), set 20 Dec 2026 after Jonathan's "modern Security
Analysis" message): do stocks bounce after holders are pushed out for reasons that are not about value?

Three events, all point-in-time from Sharadar (2016-06 on):
  a1 dividend cut to zero: a stock that paid at least 4 dividends in the prior 2 years misses its next one.
     The event date is the last dividend + 1.5 x the median gap between its recent dividends (the day an
     income fund would know the dividend has stopped); a dividend paid before that day cancels the event.
  a2 falls below $5: first close under $5 (unadjusted) after at least 250 trading days at or above $5.
     Many institutions may not hold or buy sub-$5 stocks. One event per stock per 12 months.
  a3 index-deletion proxy: each 31 May, all US common stocks are ranked by market cap (Russell's rank day).
     "Out of the 3000": ranked 1001-3000 a year earlier, now below 3000 (Russell 2000 deletion).
     "Down to small cap": ranked 1-1000 a year earlier, now 1001-3000 (Russell 1000 -> 2000 move; index
     funds tracking the 1000 sell, those tracking the 2000 buy, so the net effect is ambiguous).
     Event date = 30 June (reconstitution day).

For each event: buy at the close 1 month and 3 months after it, hold 12 months; delisted names settle at
the deal price or half the last trade; round trip 1% (>= $1M/day traded), 3% (>= $250k/day) or 6% below
(the tiny-stock cost tiers); vs IWM over the same 12 months. Event years 2017-2020 = training, 2021-2025 =
sealed (no rule was tuned: the definitions above were written before the run).
"Better half" = the top half of each event group by the trap score (bigger, little dilution over 2 years,
buybacks; run_partnership.trap_score without the code flags), ranked within the event type and year.

  python run_forced_selling.py   # writes results/forced_selling.md and forced_selling_events.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "forced_selling.md"


def cost(dv: float) -> float:
    return 0.01 if dv >= 1e6 else 0.03 if dv >= 2.5e5 else 0.06


def main() -> None:
    data = b.load()
    adj, unadj, act, dv30, sf = data["adj"], data["unadj"], data["actions"], data["dv30"], data["sf"]
    common = set(data["tickers"].index)
    idx = adj.index
    iwm = b.yahoo("IWM")
    end = idx[-1]
    exits = {}

    def px(s, t):
        if s not in exits:
            v, last, _ = b.exit_value(s, adj, act, end)
            exits[s] = (v, last)
        v, last = exits[s]
        if np.isfinite(v) and t > last:
            return v
        a = adj[s].loc[:t].dropna() if s in adj.columns else pd.Series(dtype=float)
        return a.iloc[-1] if len(a) else np.nan

    def first_close(t):
        i = idx.searchsorted(t)
        return idx[i] if i < len(idx) else None

    events = []
    # ---- a1 dividend stops
    dv = act[(act["action"] == "dividend") & act["ticker"].isin(common)].sort_values("date")
    for s, g in dv.groupby("ticker"):
        dates = g["date"].drop_duplicates().reset_index(drop=True)
        for i in range(3, len(dates)):
            hist = dates[: i + 1]
            recent = hist[hist >= hist.iloc[-1] - pd.Timedelta(days=730)]
            if len(recent) < 4:
                continue
            gap = recent.diff().dropna().median()
            due = hist.iloc[-1] + 1.5 * gap
            nxt = dates[i + 1] if i + 1 < len(dates) else None
            if nxt is not None and nxt <= due:
                continue
            if due > end - pd.Timedelta(days=60) or due < pd.Timestamp("2017-01-01"):
                break
            events.append({"type": "a1 dividend stopped", "ticker": s, "date": due})
            break                                    # one stop per stock (a later restart and stop is rare)
    # ---- a2 below $5
    U = unadj[[c for c in unadj.columns if c in common]]
    above = (U >= 5).astype(float).where(U.notna())
    run = above.rolling(250, min_periods=250).min().shift(1)        # 250 prior days all >= $5
    cross = (U < 5) & (run == 1)
    for s in cross.columns[cross.any()]:
        last = None
        for t in cross.index[cross[s].values]:
            if t < pd.Timestamp("2017-01-01"):
                continue
            if last is None or t >= last + pd.Timedelta(days=365):
                events.append({"type": "a2 fell below $5", "ticker": s, "date": t})
                last = t
    # ---- a3 rank changes
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(common)]
    daily["date"] = pd.to_datetime(daily["date"])
    ranks = {}
    for y in range(2016, 2026):
        day = pd.Timestamp(f"{y}-05-31")
        m = daily[daily["date"].between(day - pd.Timedelta(days=7), day)].sort_values("date")
        m = m.drop_duplicates("ticker", keep="last").set_index("ticker")["marketcap"].dropna()
        ranks[y] = m.rank(ascending=False)
    for y in range(2017, 2026):
        prev, now = ranks[y - 1], ranks[y]
        for s, r0 in prev.items():
            r1 = now.get(s, np.nan)
            if not np.isfinite(r1):
                continue                                  # gone (deal, delisting): not an index move
            kind = ("a3 out of the 3000" if 1000 < r0 <= 3000 and r1 > 3000 else
                    "a3 down to small cap" if r0 <= 1000 and 1000 < r1 <= 3000 else None)
            if kind:
                events.append({"type": kind, "ticker": s, "date": pd.Timestamp(f"{y}-06-30")})
    E = pd.DataFrame(events)
    # ---- trap score inputs (latest ART filed before the event)
    art = sf[sf["dimension"] == "ART"].sort_values("datekey")
    rows = []
    for e in E.itertuples():
        f = art[(art["ticker"] == e.ticker) & (art["datekey"] < e.date)]
        if f.empty:
            rows.append((np.nan, np.nan, np.nan))
            continue
        last = f.iloc[-1]
        old = f[f["datekey"] <= e.date - pd.Timedelta(days=700)]
        dil = last["sharesbas"] / old.iloc[-1]["sharesbas"] - 1 if len(old) and old.iloc[-1]["sharesbas"] else np.nan
        rows.append((last["sharesbas"], dil, -min(last["ncfcommon"] or 0, 0)))
    E[["shares", "dilution_2y", "buybacks"]] = rows
    out = []
    for e in E.itertuples():
        for lag in (1, 3):
            t0 = first_close(e.date + pd.DateOffset(months=lag))
            if t0 is None or t0 + pd.DateOffset(months=12) > end + pd.Timedelta(days=5):
                continue
            t1 = idx[min(idx.searchsorted(t0 + pd.DateOffset(months=12)), len(idx) - 1)]
            p0, p1 = px(e.ticker, t0), px(e.ticker, t1)
            v, last = exits[e.ticker]
            if not (np.isfinite(p0) and p0 > 0) or (np.isfinite(v) and t0 > last):
                continue
            d = dv30[e.ticker].asof(t0) if e.ticker in dv30.columns else np.nan
            mc = unadj[e.ticker].asof(t0) * e.shares if np.isfinite(e.shares) else np.nan
            out.append({"type": e.type, "ticker": e.ticker, "event": e.date, "lag": lag, "buy": t0, "dv": d,
                        "mcap": mc, "dilution_2y": e.dilution_2y, "buyback_yield": e.buybacks / mc if mc else np.nan,
                        "ret": p1 / p0 - 1 - cost(d if np.isfinite(d) else 0), "iwm": iwm.asof(t1) / iwm.asof(t0) - 1})
    R = pd.DataFrame(out)
    R["excess"] = R["ret"] - R["iwm"]
    R["year"] = R["event"].dt.year
    r = lambda c: R.groupby(["type", "year", "lag"])[c].rank(pct=True)
    R["trap_score"] = r("mcap").fillna(0.5) + (-R["dilution_2y"]).groupby([R["type"], R["year"], R["lag"]]).rank(pct=True).fillna(0.5) \
        + r("buyback_yield").fillna(0.5)
    R["better_half"] = R["trap_score"] >= R.groupby(["type", "year", "lag"])["trap_score"].transform("median")
    R.to_csv(b.RESULTS / "forced_selling_events.csv", index=False)

    def line(lab, S):
        if len(S) < 3:
            return f"| {lab} | {len(S)} | | | | | | | |"
        wo = S.nsmallest(len(S) - 5, "ret")["ret"].mean() if len(S) > 10 else np.nan
        yrs = S.groupby("year").apply(lambda g: g["ret"].mean() > g["iwm"].mean())
        return (f"| {lab} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | {S['iwm'].mean():+.1%} | "
                f"{S['excess'].mean():+.1%} | {(S['ret'] < -0.30).mean():.0%} | {wo:+.1%} | {yrs.sum()} of {len(yrs)} |")

    L = ["# Forced and mechanical selling: does the stock bounce afterwards?", "", *__doc__.split("\n\n")[1:4], "",
         "Returns are 12 months after buying, net of costs. \"Years ahead\" = event years in which the group's mean beat IWM's.", "",
         "| Event, buy lag, period | Buys | Mean | Median | IWM same days | Mean vs IWM | Lost >30% | Mean without best 5 | Years ahead |",
         "|---|---|---|---|---|---|---|---|---|"]
    for typ in sorted(R["type"].unique()):
        for lag in (1, 3):
            for per, lo, hi in (("2017-20", 2017, 2020), ("2021-25 sealed", 2021, 2025)):
                S = R[(R["type"] == typ) & (R["lag"] == lag) & R["year"].between(lo, hi)]
                L.append(line(f"{typ}, +{lag}m, {per}", S))
                L.append(line(f"&nbsp;&nbsp;better half by trap score", S[S["better_half"]]))
    L += ["", f"Events found: " + ", ".join(f"{k} {v}" for k, v in E["type"].value_counts().items()) + "."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
