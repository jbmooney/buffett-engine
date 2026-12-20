""""Buy at the price" watchlist (Jonathan, 20 Dec 2026): for businesses steady enough to value with some
confidence, set a value range and buy only when the price falls to the low end of it.

Point-in-time from Sharadar annual (ARY) data, each fact used only after its filing date (datekey).

Steady business, judged each month from the last 5 fiscal years filed (at least 4 needed):
  revenue never down more than 10% in a year; positive net income every year; operating margin's standard
  deviation under 5 points; not Financial Services, Real Estate, Technology or airlines (Jonathan's exclusions
  plus businesses whose earnings do not measure owner cash). At least $250k/day traded.
Value range (whole company): normalised owner earnings = median over those years of
  net income + depreciation - capital spending (all capex, so conservative), plus net cash (cash and short-term
  investments minus debt) from the latest year:
  low = OE / 10% + net cash, middle = OE / 8% + net cash, high = OE / 6% + net cash.
Buy at the first month-end close where market cap <= low value (no position held). Sell at the first month-end
  where market cap >= the entry's middle value, or after 36 months, or at the end of the data (marked to market).
  Delisted names settle at the deal price or half the last trade. Costs by liquidity tier, round trip.
Why it got cheap: "with the market" if the stock's 3-month return was no more than 15 points worse than SPY's,
  else "company-specific".

Sharadar's 10-year history starts with fiscal 2016, so 4 years of history exist only from early 2020: buys are
tested from Jan 2020 (one bear-market spring) to Nov 2025. Thresholds were fixed before the run and not tuned,
so there is no separate train period; years are reported separately.

  python run_value_watchlist.py   # writes results/value_watchlist.md and value_watchlist_trades.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "value_watchlist.md"
EXCL_SECTORS = {"Financial Services", "Real Estate", "Technology"}


def cost(dv: float) -> float:
    return 0.005 if dv >= 1e7 else 0.01 if dv >= 1e6 else 0.02


def main() -> None:
    data = b.load()
    adj, act, dv30 = data["adj"], data["actions"], data["dv30"]
    tk = pd.read_parquet(b.DATA / "SHARADAR_TICKERS.parquet")
    tk = tk[tk["table"] == "SF1"].drop_duplicates("ticker").set_index("ticker")
    ok = tk[~tk["sector"].isin(EXCL_SECTORS) & ~tk["industry"].fillna("").str.contains("Airline")
            & tk["category"].isin(b.COMMON)].index
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", filters=[("dimension", "=", "ARY")],
                         columns=["ticker", "calendardate", "datekey", "revenue", "netinc", "opinc", "depamor", "capex",
                                  "cashneq", "investmentsc", "debt"])
    sf = sf[sf["ticker"].isin(ok)].copy()
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    sf["calendardate"] = pd.to_datetime(sf["calendardate"])
    sf = sf.sort_values(["ticker", "calendardate"]).drop_duplicates(["ticker", "calendardate"], keep="last")
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(ok)]
    daily["date"] = pd.to_datetime(daily["date"])
    mcap = daily.pivot(index="date", columns="ticker", values="marketcap").sort_index() * 1e6
    spy = b.yahoo("SPY")
    months = pd.date_range("2020-01-31", adj.index[-1], freq="ME")
    idx = adj.index

    def close_on(d):
        return idx[idx.searchsorted(d, side="right") - 1]

    exits = {}

    def exit_val(s):
        if s not in exits:
            v, last, _ = b.exit_value(s, adj, act, idx[-1])
            exits[s] = (v, last)
        return exits[s]

    def px(s, t):
        v, last = exit_val(s)
        if np.isfinite(v) and t > last:
            return v
        a = adj[s].loc[:t].dropna() if s in adj.columns else pd.Series(dtype=float)
        return a.iloc[-1] if len(a) else np.nan

    steady_count, open_pos, trades = {}, {}, []
    groups = {t: g for t, g in sf.groupby("ticker")}
    for d in months:
        t = close_on(d)
        t3 = close_on(d - pd.DateOffset(months=3))
        spy3 = spy.asof(t) / spy.asof(t3) - 1
        mrow = mcap.loc[:t].iloc[-1] if len(mcap.loc[:t]) else None
        n_steady = 0
        for s, g in groups.items():
            h = g[g["datekey"] < d].tail(5)
            if len(h) < 4 or h["datekey"].iloc[-1] < d - pd.Timedelta(days=400):
                continue
            rev = h["revenue"].values
            if (rev <= 0).any() or (rev[1:] / rev[:-1] - 1 < -0.10).any() or (h["netinc"] <= 0).any():
                continue
            if (h["opinc"] / h["revenue"]).std() >= 0.05:
                continue
            oe = float(np.median(h["netinc"] + h["depamor"].fillna(0) + h["capex"].fillna(0)))
            if oe <= 0:
                continue
            n_steady += 1
            last = h.iloc[-1]
            netcash = (last["cashneq"] or 0) + (last["investmentsc"] or 0) - (last["debt"] or 0)
            low, mid = oe / 0.10 + netcash, oe / 0.08 + netcash
            mc = mrow.get(s, np.nan) if mrow is not None else np.nan
            dv = dv30[s].asof(t) if s in dv30.columns else np.nan
            if s in open_pos or not np.isfinite(mc) or not (dv >= 2.5e5) or low <= 0:
                continue
            if mc <= low:
                p0 = px(s, t)
                p3 = px(s, t3)
                if not (np.isfinite(p0) and p0 > 0):
                    continue
                rel = (p0 / p3 - 1) - spy3 if np.isfinite(p3) and p3 > 0 else np.nan
                open_pos[s] = {"ticker": s, "entry": t, "p0": p0, "mc0": mc, "low": low, "mid": mid, "dv": dv,
                               "spy0": spy.asof(t), "why": "with the market" if rel >= -0.15 else "company-specific",
                               "rel3m": rel, "spy3m": spy3}
        steady_count[d] = n_steady
        # exits
        for s in list(open_pos):
            p = open_pos[s]
            if p["entry"] == t:
                continue
            mc = mrow.get(s, np.nan) if mrow is not None else np.nan
            v, lastday = exit_val(s)
            gone = np.isfinite(v) and t > lastday
            hit = np.isfinite(mc) and mc >= p["mid"]
            old = t >= p["entry"] + pd.DateOffset(months=36)
            if gone or hit or old:
                trades.append(dict(p, exit=t, reason="delisted" if gone else "reached value" if hit else "36 months",
                                   ret=px(s, t) / p["p0"] - 1 - 2 * cost(p["dv"]), spy=spy.asof(t) / p["spy0"] - 1))
                del open_pos[s]
    end = idx[-1]
    for s, p in open_pos.items():
        trades.append(dict(p, exit=end, reason="still open", ret=px(s, end) / p["p0"] - 1 - 2 * cost(p["dv"]),
                           spy=spy.asof(end) / p["spy0"] - 1))
    T = pd.DataFrame(trades)
    T["years"] = ((T["exit"] - T["entry"]).dt.days / 365.25).clip(lower=1 / 12)
    T["excess"] = T["ret"] - T["spy"]
    T.to_csv(b.RESULTS / "value_watchlist_trades.csv", index=False)

    def row(lab, S):
        if S.empty:
            return f"| {lab} | 0 | | | | | | | |"
        wo = S.nsmallest(len(S) - 5, "ret")["ret"].mean() if len(S) > 5 else np.nan
        ann = (1 + S["ret"]).prod() ** (1 / S["years"].sum()) - 1 if (1 + S["ret"]).min() > 0 else np.nan
        return (f"| {lab} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | {S['spy'].mean():+.1%} | "
                f"{S['excess'].mean():+.1%} | {(S['excess'] > 0).mean():.0%} | {(S['ret'] < -0.30).mean():.0%} | {wo:+.1%} |")

    sc = pd.Series(steady_count)
    L = ["# \"Buy at the price\" watchlist: steady businesses bought at the low end of a value range", "",
         __doc__.split("\n\n")[1], "", __doc__.split("\n\n")[2], "", __doc__.split("\n\n")[3], "", __doc__.split("\n\n")[4], "",
         f"Steady businesses passing the test at a month-end: median {sc.median():.0f}, range {sc.min():.0f}-{sc.max():.0f} "
         f"(of ~{len(ok)} non-excluded common stocks in the data).", "",
         "| Group | Trades | Mean return | Median | SPY same days | Mean vs SPY | Beat SPY | Lost >30% | Mean without best 5 |",
         "|---|---|---|---|---|---|---|---|---|"]
    L.append(row("All", T))
    for w in ("with the market", "company-specific"):
        L.append(row(w, T[T["why"] == w]))
    for y in sorted(T["entry"].dt.year.unique()):
        L.append(row(f"Bought in {y}", T[T["entry"].dt.year == y]))
    for r in ("reached value", "36 months", "delisted", "still open"):
        L.append(row(f"Exit: {r}", T[T["reason"] == r]))
    L += ["", "Average holding: {:.1f} years. Typical buys (largest by market cap at entry):".format(T["years"].mean()), "",
          "| Bought | Ticker | Why cheap | Return | SPY | Exit |", "|---|---|---|---|---|---|"]
    for r in T.sort_values("mc0", ascending=False).head(25).itertuples():
        L.append(f"| {r.entry:%Y-%m} | {r.ticker} | {r.why} | {r.ret:+.0%} | {r.spy:+.0%} | {r.reason} {r.exit:%Y-%m} |")
    L += ["", "Worst 10:", "", "| Bought | Ticker | Why cheap | Return | SPY | Exit |", "|---|---|---|---|---|---|"]
    for r in T.nsmallest(10, "ret").itertuples():
        L.append(f"| {r.entry:%Y-%m} | {r.ticker} | {r.why} | {r.ret:+.0%} | {r.spy:+.0%} | {r.reason} {r.exit:%Y-%m} |")
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
