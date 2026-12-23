"""Takeover fingerprint (nightly queue item (b), 23 Dec 2026): can the numbers of past takeover targets flag
the next ones early enough to earn the takeover premium?

Universe each month-end: US common stocks, $100M-$10B market cap (Sharadar DAILY), at least $250k a day
traded, price >= $1. Label: the stock becomes a takeover target (merger vote, tender offer, going private or
written-consent merger in results/deals_backtest_takeovers.csv, dated by the announcement 8-K in
results/deals_announcement.csv where found, else by the deal filing) within the next 12 months.

Features, all known at the month-end (latest trailing-twelve-month SF1 row filed before it, prices up to it):
log market cap, book/price, EBITDA/EV, free cash flow/EV, revenue growth over a year, gross margin, return on
assets, debt/assets, cash/market cap, R&D/revenue, change in share count over a year, 12-month and 1-month
price return, distance below the 52-week high, 6-month volatility, and the sector.

Model: L2-regularised logistic regression (scikit-learn, C=0.1, features ranked to percentiles within each
month so it compares like with like). Trained once on month-ends 2017-01 to 2019-12 (labels end Dec 2020).
Sealed test: month-ends 2021-01 to 2024-12 (labels end Dec 2025, the end of the deals list), and 2025 for
returns only. Each month buy the top 30 by score, equal weight, hold 12 months; delisted names settle at the
last trade if acquired, else half of it; round trip 1% (>= $1M a day), 3% below. Compared with IWM and with
the whole universe equal-weighted over the same 12 months (the second removes the small-cap effect). No
setting was tuned on the test years.

  python run_takeover.py   # writes results/takeover_fingerprint.md and takeover_fingerprint_picks.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

import run_sharadar_backtest as b

OUT = b.RESULTS / "takeover_fingerprint.md"
TRAIN = ("2017-01-01", "2019-12-31")
TEST = ("2021-01-01", "2025-12-31")
LABELLED_TO = pd.Timestamp("2025-12-31")
TOP = 30
FEATS = ["log_mcap", "bp", "ebitda_ev", "fcf_ev", "rev_growth", "gross_margin", "roa", "debt_assets",
         "cash_mcap", "rnd_rev", "share_change", "ret12", "ret1", "off_high", "vol6"]


def cost(dv: float) -> float:
    return 0.01 if dv >= 1e6 else 0.03


def deals() -> pd.DataFrame:
    t = pd.read_csv(b.RESULTS / "deals_backtest_takeovers.csv", parse_dates=["filed"])
    a = pd.read_csv(b.RESULTS / "deals_announcement.csv", parse_dates=["announced", "filed"])
    t = t.merge(a[["ticker", "filed", "announced"]], on=["ticker", "filed"], how="left")
    t["date"] = t["announced"].fillna(t["filed"])
    return t[["ticker", "date"]].dropna().sort_values("date")


def main() -> None:
    data = b.load()
    adj, act, dv30, unadj = data["adj"], data["actions"], data["dv30"], data["unadj"]
    tk = data["tickers"]
    common = set(tk.index)
    cols = ["ticker", "dimension", "datekey", "assets", "cashneq", "debt", "equity", "ebitda", "fcf", "revenue",
            "gp", "netinc", "rnd", "sharesbas"]
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols, filters=[("dimension", "==", "ART")])
    sf = sf[sf["ticker"].isin(common)].copy()
    sf["datekey"] = pd.to_datetime(sf["datekey"]).astype("datetime64[ns]")
    sf = sf.sort_values(["ticker", "datekey"])
    # values a year earlier, as filed then
    prev = sf[["ticker", "datekey", "revenue", "sharesbas"]].copy()
    prev["datekey"] = prev["datekey"] + pd.Timedelta(days=365)
    sf = pd.merge_asof(sf.sort_values("datekey"), prev.sort_values("datekey").rename(
        columns={"revenue": "rev_1y", "sharesbas": "sh_1y"}), on="datekey", by="ticker",
        tolerance=pd.Timedelta(days=60), direction="backward")
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(common)]
    daily["date"] = pd.to_datetime(daily["date"])
    mc = daily.pivot(index="date", columns="ticker", values="marketcap").sort_index() * 1e6
    D = deals()
    idx = adj.index
    rets = adj.pct_change(fill_method=None)
    months = pd.date_range("2017-01-31", "2025-12-31", freq="ME")
    rows = []
    for m in months:
        t = idx[idx <= m][-1]
        cap = mc.loc[:t].iloc[-5:].ffill().iloc[-1].dropna()
        live = cap[cap.between(1e8, 1e10)].index
        dv = dv30.loc[t].reindex(live)
        px = unadj.loc[t].reindex(live)
        live = dv[(dv >= 2.5e5) & (px >= 1)].index
        if not len(live):
            continue
        f = sf[sf["datekey"] < t].groupby("ticker").tail(1).set_index("ticker").reindex(live)
        f = f[f["datekey"] >= t - pd.Timedelta(days=200)]
        live = f.index
        a = adj[live].loc[:t]
        cp = cap.reindex(live)
        ev = cp + f["debt"].fillna(0) - f["cashneq"].fillna(0)
        rev = f["revenue"].where(f["revenue"] > 0)
        X = pd.DataFrame({
            "log_mcap": np.log(cp), "bp": f["equity"] / cp, "ebitda_ev": f["ebitda"] / ev.where(ev > 0),
            "fcf_ev": f["fcf"] / ev.where(ev > 0), "rev_growth": f["revenue"] / f["rev_1y"].where(f["rev_1y"] > 0) - 1,
            "gross_margin": f["gp"] / rev, "roa": f["netinc"] / f["assets"].where(f["assets"] > 0),
            "debt_assets": f["debt"] / f["assets"].where(f["assets"] > 0), "cash_mcap": f["cashneq"] / cp,
            "rnd_rev": f["rnd"].fillna(0) / rev,
            "share_change": f["sharesbas"] / f["sh_1y"].where(f["sh_1y"] > 0) - 1,
            "ret12": a.iloc[-1] / a.iloc[-253] - 1 if len(a) > 253 else np.nan,
            "ret1": a.iloc[-1] / a.iloc[-22] - 1,
            "off_high": a.iloc[-1] / a.iloc[-253:].max() - 1,
            "vol6": rets[live].loc[:t].iloc[-126:].std() * np.sqrt(252),
        }, index=live)
        X["sector"] = tk["sector"].reindex(live).fillna("None").values
        X["date"] = m
        X["t0"] = t
        X["dv"] = dv.reindex(live)
        g = D[(D["date"] > m) & (D["date"] <= m + pd.DateOffset(months=12))]
        X["target"] = X.index.isin(set(g["ticker"])).astype(int)
        rows.append(X)
    P = pd.concat(rows).rename_axis("ticker").reset_index()
    P["labelled"] = P["date"] + pd.DateOffset(months=12) <= LABELLED_TO
    # rank features within each month (NaN -> middle), plus sector dummies
    R = P.groupby("date")[FEATS].rank(pct=True).fillna(0.5)
    S = pd.get_dummies(P["sector"], prefix="sec", dtype=float)
    Z = pd.concat([R, S], axis=1)
    tr = P["date"].between(*TRAIN)
    model = LogisticRegression(C=0.1, max_iter=2000).fit(Z[tr], P.loc[tr, "target"])
    P["score"] = model.predict_proba(Z)[:, 1]
    te = P["date"].between(*TEST)
    auc_tr = roc_auc_score(P.loc[tr, "target"], P.loc[tr, "score"])
    lab_te = te & P["labelled"]
    auc_te = roc_auc_score(P.loc[lab_te, "target"], P.loc[lab_te, "score"])

    # ---- returns of the top 30 each month, and of the whole universe
    end = idx[-1]
    iwm = b.yahoo("IWM")
    exits = {}

    def fwd(s, t0):
        t1 = t0 + pd.DateOffset(months=12)
        if t1 > end:
            return np.nan
        p0 = adj.at[t0, s]
        p1 = adj[s].loc[:t1].dropna()
        if not np.isfinite(p0) or p1.empty:
            return np.nan
        if p1.index[-1] < t1 - pd.Timedelta(days=10):
            if s not in exits:
                exits[s] = b.exit_value(s, adj, act, end)[0]
            v = exits[s]
            return v / p0 - 1 if np.isfinite(v) else np.nan
        return p1.iloc[-1] / p0 - 1

    picks, months_out = [], []
    for m, g in P[P["date"].between(TRAIN[0], TEST[1])].groupby("date"):
        t0 = g["t0"].iloc[0]
        if t0 + pd.DateOffset(months=12) > end:
            continue
        top = g.nlargest(TOP, "score").copy()
        top["ret"] = [fwd(s, t0) - cost(d) for s, d in zip(top["ticker"], top["dv"].fillna(0))]
        uni = g.sample(min(len(g), 400), random_state=0)            # a fixed sample keeps the run short
        u = np.nanmean([fwd(s, t0) - cost(d) for s, d in zip(uni["ticker"], uni["dv"].fillna(0))])
        t1 = idx[min(idx.searchsorted(t0 + pd.DateOffset(months=12)), len(idx) - 1)]
        i = iwm.asof(t1) / iwm.asof(t0) - 1
        top["iwm"], top["universe"] = i, u
        picks.append(top)
        months_out.append({"date": m, "top": top["ret"].mean(), "hit": top["target"].mean() if top["labelled"].iloc[0]
                           else np.nan, "base": g["target"].mean() if g["labelled"].iloc[0] else np.nan,
                           "universe": u, "iwm": i, "n": len(g)})
    K = pd.concat(picks)
    K[["date", "ticker", "score", "target", "ret", "iwm", "universe", "log_mcap", "sector"]].to_csv(
        b.RESULTS / "takeover_fingerprint_picks.csv", index=False)
    M = pd.DataFrame(months_out)
    M["year"] = M["date"].dt.year
    K["year"] = K["date"].dt.year

    coef = pd.Series(model.coef_[0], index=Z.columns).sort_values()
    L = ["# Takeover fingerprint: can past targets' numbers flag the next ones?", "", *__doc__.split("\n\n")[1:5], "",
         f"Rows: {len(P):,} stock-months, {int(P['target'].sum()):,} of them a target within 12 months "
         f"(base rate {P.loc[P['labelled'], 'target'].mean():.1%}).", "",
         "## Does the model find targets?", "",
         f"Ranking quality (AUC, 0.5 = coin toss): training years {auc_tr:.2f}, sealed {auc_te:.2f}.", "",
         "| Period | Top-30 hit rate (target within 12 months) | Base rate | Lift |", "|---|---|---|---|"]
    for lab, lo, hi in (("Train 2017-19", *TRAIN), ("Gap 2020", "2020-01-01", "2020-12-31"),
                        ("Sealed 2021-24", "2021-01-01", "2024-12-31")):
        s = M[M["date"].between(lo, hi)].dropna(subset=["hit"])
        L.append(f"| {lab} | {s['hit'].mean():.1%} | {s['base'].mean():.1%} | {s['hit'].mean() / s['base'].mean():.1f}x |")
    L += ["", "## Returns (12 months after each month's buy, net of costs)", "",
          "| Period | Monthly cohorts | Top 30 mean | Top 30 median stock | Without best 5 stocks | Universe (equal wt) | IWM | Top 30 vs IWM | Cohorts beating IWM | Years ahead of IWM |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("Train 2017-19", *TRAIN), ("Gap 2020", "2020-01-01", "2020-12-31"), ("Sealed 2021-25", *TEST)):
        s = M[M["date"].between(lo, hi)]
        k = K[K["date"].between(lo, hi)]
        wo = k.nsmallest(len(k) - 5, "ret")["ret"].mean()
        yrs = s.groupby("year").apply(lambda g: g["top"].mean() > g["iwm"].mean())
        L.append(f"| {lab} | {len(s)} | {s['top'].mean():+.1%} | {k['ret'].median():+.1%} | {wo:+.1%} | "
                 f"{s['universe'].mean():+.1%} | {s['iwm'].mean():+.1%} | {s['top'].mean() - s['iwm'].mean():+.1%} | "
                 f"{(s['top'] > s['iwm']).mean():.0%} | {yrs.sum()} of {len(yrs)} |")
    L += ["", "By sealed year:", "", "| Buy year | Top 30 | Universe | IWM | Hit rate |", "|---|---|---|---|---|"]
    for y, s in M[M["date"].between(*TEST)].groupby("year"):
        L.append(f"| {y} | {s['top'].mean():+.1%} | {s['universe'].mean():+.1%} | {s['iwm'].mean():+.1%} | "
                 f"{s['hit'].mean():.1%} |" if s["hit"].notna().any() else
                 f"| {y} | {s['top'].mean():+.1%} | {s['universe'].mean():+.1%} | {s['iwm'].mean():+.1%} | n/a |")
    L += ["", "## What the model learned (weights on percentile ranks; positive = more likely a target)", "",
          "| Feature | Weight |", "|---|---|"]
    for c, v in pd.concat([coef.head(6), coef.tail(6)]).items():
        L.append(f"| {c} | {v:+.2f} |")
    sec = K[K["date"].between(*TEST)]["sector"].value_counts(normalize=True).head(4)
    L += ["", "Sealed picks by sector: " + ", ".join(f"{k} {v:.0%}" for k, v in sec.items()) + "."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
