"""Serial acquirers (nightly queue item (c), 24 Dec 2026): do small companies that keep buying businesses
with cash, without issuing many shares, while gross profit and returns on capital rise, beat IWM?

The idea comes from the Constellation Software / Judges Scientific / Lifco style of compounder, which is a
hindsight risk: those are famous because they won. The rule is mechanical and fixed before any return was
looked at:

* Formed every 30 June 2017-2025 (most fiscal years are filed by then), from annual (ARY) rows filed before
  that day; US common stocks reporting in US dollars; market cap $100M-$2B (Sharadar DAILY); at least
  $250k a day traded; price >= $1.
* Serial: cash spent on acquisitions (SF1 ncfbus) in at least 2 of the last 3 fiscal years, adding up to
  at least 10% of today's market cap.
* Little dilution: basic shares up no more than 2% a year over the two years.
* Getting better: gross profit higher than two years earlier, and return on invested capital (SF1 roic)
  positive and at least its level two years earlier.
* Equal weight, held 12 months; delisted names settle at the last trade if acquired, else half of it;
  round trip 1% (>= $1M a day traded) or 3%. Compared with IWM and with the whole universe equal-weighted
  over the same days. Formations 2017-2020 = training, 2021-2025 = sealed. Nothing was tuned.

  python run_serial_acquirers.py   # writes results/serial_acquirers.md and serial_acquirers_picks.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "serial_acquirers.md"


def cost(dv: float) -> float:
    return 0.01 if dv >= 1e6 else 0.03


def main() -> None:
    data = b.load()
    adj, act, dv30, unadj, tk = data["adj"], data["actions"], data["dv30"], data["unadj"], data["tickers"]
    common = set(tk.index)
    cols = ["ticker", "dimension", "datekey", "ncfbus", "gp", "roic", "sharesbas", "fxusd"]
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols, filters=[("dimension", "==", "ARY")])
    sf = sf[sf["ticker"].isin(common)].copy()
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(common)]
    daily["date"] = pd.to_datetime(daily["date"])
    iwm = b.yahoo("IWM")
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

    rows, uni_rows = [], []
    for y in range(2017, 2026):
        day = pd.Timestamp(f"{y}-06-30")
        t0 = idx[idx.searchsorted(day)]
        t1 = idx[min(idx.searchsorted(t0 + pd.DateOffset(months=12)), len(idx) - 1)]
        if t0 + pd.DateOffset(months=12) > end + pd.Timedelta(days=5):
            continue
        cap = daily[daily["date"].between(day - pd.Timedelta(days=7), day)].sort_values("date") \
            .drop_duplicates("ticker", keep="last").set_index("ticker")["marketcap"] * 1e6
        cap = cap[cap.between(1e8, 2e9)]
        dv = dv30.loc[t0].reindex(cap.index)
        px = unadj.loc[t0].reindex(cap.index)
        live = dv[(dv >= 2.5e5) & (px >= 1)].index
        f = sf[(sf["datekey"] < day) & sf["ticker"].isin(live)].sort_values("datekey")
        last3 = f.groupby("ticker").tail(3)
        g = last3.groupby("ticker")
        n = g.size()
        ok = n[n == 3].index
        last = g.tail(1).set_index("ticker").reindex(ok)
        first = g.head(1).set_index("ticker").reindex(ok)
        acq = (-last3.set_index("ticker")["ncfbus"].clip(upper=0)).groupby(level=0)
        spent = acq.sum().reindex(ok)
        years_buying = (acq.apply(lambda s: (s > 0).sum())).reindex(ok)
        usd = (g["fxusd"].apply(lambda s: (s.fillna(1) == 1).all())).reindex(ok)
        fresh = last["datekey"] >= day - pd.Timedelta(days=500)
        dil = (last["sharesbas"] / first["sharesbas"]) ** 0.5 - 1
        c = cap.reindex(ok)
        sel = (usd & fresh & (years_buying >= 2) & (spent >= 0.10 * c) & (dil <= 0.02)
               & (last["gp"] > first["gp"]) & (last["roic"] > 0) & (last["roic"] >= first["roic"]))
        picks = sel[sel].index
        i = iwm.asof(t1) / iwm.asof(t0) - 1
        u = [fwd(s, t0, t1) - cost(dv.get(s, 0)) for s in live]
        uni_rows.append({"year": y, "universe": np.nanmean(u), "iwm": i, "n_universe": len(live)})
        for s in picks:
            r = fwd(s, t0, t1)
            if np.isfinite(r):
                rows.append({"year": y, "ticker": s, "ret": r - cost(dv.get(s, 0)), "iwm": i,
                             "mcap": c[s], "acq_to_mcap": spent[s] / c[s], "share_growth": dil[s],
                             "roic": last.at[s, "roic"], "sector": tk.at[s, "sector"] if s in tk.index else ""})
    P = pd.DataFrame(rows)
    U = pd.DataFrame(uni_rows).set_index("year")
    P["excess"] = P["ret"] - P["iwm"]
    P.to_csv(b.RESULTS / "serial_acquirers_picks.csv", index=False)

    def line(lab, S, years):
        if len(S) < 3:
            return f"| {lab} | {len(S)} | | | | | | | | |"
        wo = S.nsmallest(len(S) - 5, "ret")["ret"].mean() if len(S) > 10 else np.nan
        by = S.groupby("year")["ret"].mean()
        ahead = sum(by.get(y, np.nan) > U.at[y, "iwm"] for y in years if y in by.index)
        return (f"| {lab} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | {wo:+.1%} | "
                f"{U.loc[years, 'universe'].mean():+.1%} | {U.loc[years, 'iwm'].mean():+.1%} | "
                f"{by.mean() - U.loc[by.index, 'iwm'].mean():+.1%} | {(S['ret'] < -0.30).mean():.0%} | "
                f"{ahead} of {len(by)} |")

    L = ["# Serial acquirers: do small, steady buyers of businesses beat IWM?", "", *__doc__.split("\n\n")[1:3], "",
         "Returns are 12 months after each 30 June, net of costs. The yearly average weighs each formation year "
         "equally; \"Years ahead\" = formation years in which the picks' mean beat IWM.", "",
         "| Period | Picks | Mean | Median | Mean without best 5 | Universe (equal wt) | IWM | Yearly avg vs IWM | Lost >30% | Years ahead |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    tr, te = [y for y in range(2017, 2021) if y in U.index], [y for y in range(2021, 2026) if y in U.index]
    L.append(line("Train 2017-20", P[P["year"].isin(tr)], tr))
    L.append(line("Sealed 2021-25", P[P["year"].isin(te)], te))
    L += ["", "| Formed | Picks | Mean | Median | Universe | IWM | Names |", "|---|---|---|---|---|---|---|"]
    for y in U.index:
        S = P[P["year"] == y]
        L.append(f"| {y} | {len(S)} | {S['ret'].mean():+.1%} | {S['ret'].median():+.1%} | {U.at[y, 'universe']:+.1%} | "
                 f"{U.at[y, 'iwm']:+.1%} | {', '.join(S.sort_values('ret', ascending=False)['ticker'])} |")
    top = P.nlargest(5, "ret")
    L += ["", "Biggest contributors: " + ", ".join(f"{r.ticker} {r.year} {r.ret:+.0%}" for r in top.itertuples()) + ".",
          "", "Sectors of all picks: " + ", ".join(f"{k} {v}" for k, v in P["sector"].value_counts().head(5).items()) + "."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
