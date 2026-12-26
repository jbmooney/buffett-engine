"""Intangible-adjusted value (nightly queue item (d), 26 Dec 2026): does "cheap" work better once research
and brand-building are counted as assets, the way a buyer of the whole business would count them?

Plain book value treats a company's R&D and much of its selling and admin spending as expenses that vanish,
so knowledge-heavy firms look dear and old-economy firms look cheap. The fix tried here is the common one in
the literature (Peters-Taylor, Arnott et al. 2021, Eisfeldt-Kim-Papanikolaou): add an estimate of the
intangible capital that spending built. The rule was fixed before any return was looked at:

* Formed every 30 June 2017-2025 from annual (ARY) rows filed before that day (the newest within 500 days);
  US common stocks reporting in US dollars; financials, real estate and utilities left out (their book value
  means something else); market cap at least $300M (Sharadar DAILY); at least $1M a day traded; price >= $1.
* Intangible capital = 5 x R&D + 1.2 x SG&A of the latest fiscal year. That is the steady-state stock of a
  flow that grows 5% a year and wears out at 15% a year (R&D), with 30% of SG&A counted as brand and
  organisation capital wearing out at 20% a year: R&D / (0.05 + 0.15) and 0.3 x SG&A / (0.05 + 0.20).
  (Sharadar's annual history starts with fiscal 2016, too short to build the stock year by year.)
* Three cheapest fifths of the universe, equal weight, held 12 months:
  - INT: highest (book equity + intangible capital) / market cap;
  - BM: highest book equity / market cap (plain value, the thing being fixed);
  - EP: highest net income / market cap among profitable firms (cheapest on P/E).
* Delisted names settle at the last trade if acquired, else half of it; round trip 1%. Compared with SPY,
  IWM and the whole universe equal-weighted. Formations 2017-2020 = training, 2021-2025 = sealed.
  Nothing was tuned.

  python run_intangible_value.py   # writes results/intangible_value.md and intangible_value_picks.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "intangible_value.md"
COST = 0.01
SKIP = {"Financial Services", "Real Estate", "Utilities"}


def main() -> None:
    data = b.load()
    adj, act, dv30, unadj, tk = data["adj"], data["actions"], data["dv30"], data["unadj"], data["tickers"]
    ok_tk = tk[~tk["sector"].isin(SKIP)]
    if "category" in ok_tk.columns:
        ok_tk = ok_tk[ok_tk["category"].fillna("").str.contains("Domestic Common")]
    common = set(ok_tk.index)
    cols = ["ticker", "dimension", "datekey", "rnd", "sgna", "equity", "netinc", "fxusd"]
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols, filters=[("dimension", "==", "ARY")])
    sf = sf[sf["ticker"].isin(common)].copy()
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(common)]
    daily["date"] = pd.to_datetime(daily["date"])
    spy, iwm = b.yahoo("SPY"), b.yahoo("IWM")
    idx, end = adj.index, adj.index[-1]
    exits: dict[str, float] = {}

    def fwd(s, t0, t1):
        p0 = adj.at[t0, s] if s in adj.columns else np.nan
        if not np.isfinite(p0):
            return np.nan
        p = adj[s].loc[:t1].dropna()
        if p.index[-1] < t1 - pd.Timedelta(days=10):
            if s not in exits:
                exits[s] = b.exit_value(s, adj, act, end)[0]
            return exits[s] / p0 - 1 if np.isfinite(exits[s]) else np.nan
        return p.iloc[-1] / p0 - 1

    rows, uni = [], []
    for y in range(2017, 2026):
        day = pd.Timestamp(f"{y}-06-30")
        t0 = idx[idx.searchsorted(day)]
        if t0 + pd.DateOffset(months=12) > end + pd.Timedelta(days=5):
            continue
        t1 = idx[min(idx.searchsorted(t0 + pd.DateOffset(months=12)), len(idx) - 1)]
        cap = daily[daily["date"].between(day - pd.Timedelta(days=7), day)].sort_values("date") \
            .drop_duplicates("ticker", keep="last").set_index("ticker")["marketcap"] * 1e6
        cap = cap[cap >= 3e8]
        dv = dv30.loc[t0].reindex(cap.index)
        px = unadj.loc[t0].reindex(cap.index)
        live = dv[(dv >= 1e6) & (px >= 1)].index
        f = sf[(sf["datekey"] < day) & (sf["datekey"] >= day - pd.Timedelta(days=500)) & sf["ticker"].isin(live)]
        f = f.sort_values("datekey").drop_duplicates("ticker", keep="last").set_index("ticker")
        f = f[f["fxusd"].fillna(1) == 1]
        c = cap.reindex(f.index)
        intang = 5 * f["rnd"].fillna(0).clip(lower=0) + 1.2 * f["sgna"].fillna(0).clip(lower=0)
        sig = pd.DataFrame({
            "INT": (f["equity"] + intang) / c,
            "BM": f["equity"] / c,
            "EP": (f["netinc"] / c).where(f["netinc"] > 0),
        })
        names = f.index
        rets = pd.Series({s: fwd(s, t0, t1) for s in names}).dropna() - COST
        uni.append({"year": y, "universe": rets.mean(), "spy": spy.asof(t1) / spy.asof(t0) - 1,
                    "iwm": iwm.asof(t1) / iwm.asof(t0) - 1, "n": len(rets)})
        n5 = len(rets) // 5
        for k in sig.columns:
            s = sig[k].reindex(rets.index).dropna()
            for t in s.nlargest(n5 if k != "EP" else min(n5, len(s))).index:
                rows.append({"year": y, "rule": k, "ticker": t, "ret": rets[t], "mcap": c[t],
                             "int_share": intang[t] / (f.at[t, "equity"] + intang[t]) if (f.at[t, "equity"] + intang[t]) else np.nan,
                             "sector": tk.at[t, "sector"]})
    P = pd.DataFrame(rows)
    U = pd.DataFrame(uni).set_index("year")
    P.to_csv(b.RESULTS / "intangible_value_picks.csv", index=False)

    def line(lab, S, years):
        if len(S) < 10:
            return f"| {lab} | {len(S)} | | | | | | | | |"
        by = S.groupby("year")["ret"].mean()
        wo5 = S.nsmallest(len(S) - 5, "ret")["ret"].mean()
        wob = by.drop(by.idxmax()).mean() if len(by) > 1 else np.nan
        ahead = sum(by[y] > U.at[y, "spy"] for y in by.index)
        return (f"| {lab} | {len(S)} | {by.mean():+.1%} | {S['ret'].median():+.1%} | {wo5:+.1%} | {wob:+.1%} | "
                f"{(by - U.loc[by.index, 'universe']).mean():+.1%} | {(by - U.loc[by.index, 'spy']).mean():+.1%} | "
                f"{(S['ret'] < -0.30).mean():.0%} | {ahead} of {len(by)} |")

    tr = [y for y in range(2017, 2021) if y in U.index]
    te = [y for y in range(2021, 2026) if y in U.index]
    L = ["# Intangible-adjusted value: is \"cheap\" better once R&D and brand count as assets?", "",
         *__doc__.split("\n\n")[1:3], "",
         "Returns are 12 months after each 30 June, net of a 1% round trip. \"Yearly avg\" weighs each formation "
         "year equally; \"without best year\" drops each rule's own best year; \"Years ahead\" = years the "
         "rule's mean beat SPY.", "",
         "| Rule, period | Picks | Yearly avg | Median | Without best 5 | Without best year | vs universe | vs SPY | Lost >30% | Years ahead of SPY |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k, lab in (("INT", "Intangible-adjusted B/M"), ("BM", "Plain B/M"), ("EP", "Cheapest P/E")):
        L.append(line(f"{lab}, train 2017-20", P[(P["rule"] == k) & P["year"].isin(tr)], tr))
        L.append(line(f"{lab}, sealed 2021-25", P[(P["rule"] == k) & P["year"].isin(te)], te))
    for lab, ys in (("train 2017-20", tr), ("sealed 2021-25", te)):
        L.append(f"| Universe (equal wt), {lab} | {int(U.loc[ys, 'n'].mean())}/yr | {U.loc[ys, 'universe'].mean():+.1%} | | | | | "
                 f"{(U.loc[ys, 'universe'] - U.loc[ys, 'spy']).mean():+.1%} | | |")
        L.append(f"| SPY / IWM, {lab} | | {U.loc[ys, 'spy'].mean():+.1%} / {U.loc[ys, 'iwm'].mean():+.1%} | | | | | | | |")
    L += ["", "| Formed | Universe | SPY | IWM | Intangible B/M | Plain B/M | Cheapest P/E |", "|---|---|---|---|---|---|---|"]
    for y in U.index:
        m = P[P["year"] == y].groupby("rule")["ret"].mean()
        L.append(f"| {y} | {U.at[y, 'universe']:+.1%} | {U.at[y, 'spy']:+.1%} | {U.at[y, 'iwm']:+.1%} | "
                 f"{m.get('INT', np.nan):+.1%} | {m.get('BM', np.nan):+.1%} | {m.get('EP', np.nan):+.1%} |")
    I = P[P["rule"] == "INT"]
    top = I.nlargest(5, "ret")
    L += ["", "Intangible rule, biggest contributors: "
          + ", ".join(f"{r.ticker} {r.year} {r.ret:+.0%}" for r in top.itertuples()) + ".",
          "Intangible rule, sectors: " + ", ".join(f"{k} {v}" for k, v in I["sector"].value_counts().head(6).items())
          + f". Median share of adjusted book that is intangible: {I['int_share'].median():.0%}.",
          "Overlap with plain B/M picks: "
          + f"{len(set(zip(I.year, I.ticker)) & set(zip(P[P.rule == 'BM'].year, P[P.rule == 'BM'].ticker))) / max(len(I), 1):.0%}."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
