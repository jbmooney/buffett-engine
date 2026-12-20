"""Two free tests proposed by an outside AI after the post-mortem (Jonathan, 20 Dec 2026).

1. "SPY-core + right-tail barbell": 70% large-cap momentum (top 30 by 12-1 momentum among $10B+ companies after
   dropping the bottom 20% by quality, cap-weighted), 20% biotechs below net cash with 2+ years of runway
   ($250k/day floor, equal weight), 10% SPY; sleeves rebalanced to those weights monthly.
2. Phase 1 quality, no DCF: the top 25 of each survivorship-free S&P 500 screen (2017/19/21/23), cap-weighted,
   bought and held to the end of the data, against SPY.

Unlike the earlier tests, returns here are an investable portfolio path: each sleeve is split into 12 monthly
slots, one re-formed each month and held 12 months (so a month's portfolio holds 12 cohorts, value-weighted),
round-trip costs charged at each re-formation, delisted names settled at the deal price or half the last trade.
Compound annual growth, yearly returns, worst drawdown (month-end) and correlations are reported.

The barbell's parts were chosen after seeing 2017-2025, so its backtest is in-sample by construction: it checks
the portfolio arithmetic (drawdowns, diversification), not whether the idea has an edge. Only the forward shadow
can show that.

  python run_barbell.py   # writes results/barbell.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_cash_biotech as cb
import run_pattern_search as ps
import run_sharadar_backtest as b

OUT = b.RESULTS / "barbell.md"
WEIGHTS = {"momentum": 0.70, "biotech": 0.20, "spy": 0.10}


class Prices:
    def __init__(self, data):
        self.adj, self.act = data["adj"], data["actions"]
        self.idx = self.adj.index
        self._exit = {}

    def first_after(self, d):
        return self.idx[self.idx.searchsorted(d, side="right")]

    def value(self, sym, t):
        """Adjusted price of sym at t; a name that stopped trading before t is held at its exit value."""
        if sym not in self.adj.columns:
            return np.nan
        s = self.adj[sym]
        if sym not in self._exit:
            v, last, _ = b.exit_value(sym, self.adj, self.act, self.idx[-1])
            self._exit[sym] = (v, last)
        v, last = self._exit[sym]
        if np.isfinite(v) and t > last:
            return v
        return s.loc[:t].dropna().iloc[-1] if s.loc[:t].notna().any() else np.nan


def slot_sim(picks: dict, months: list, P: Prices, spy: pd.Series, cost: dict) -> pd.Series:
    """Monthly returns of a sleeve run as 12 overlapping slots. picks[d] = {ticker: weight}; cost[d] = round trip."""
    n = len(months)
    slot_val = np.ones(12)
    holding = [None] * 12            # (t0, {sym: (w, p0)}) or None = in SPY
    rets = []
    for k in range(n - 1):
        d, t = months[k], P.first_after(months[k])
        j = k % 12
        if True:  # every slot re-forms on its own month
            # re-form slot j at t (first formation or 12 months after the last)
            if d in picks and picks[d]:
                hold = {}
                for s, w in picks[d].items():
                    p0 = P.value(s, t)
                    if np.isfinite(p0) and p0 > 0:
                        hold[s] = (w, p0)
                tot = sum(w for w, _ in hold.values())
                hold = {s: (w / tot, p0) for s, (w, p0) in hold.items()} if tot > 0 else {}
                if hold:
                    slot_val[j] *= 1 - cost.get(d, 0.01)
                    holding[j] = (t, hold)
                else:
                    holding[j] = None
            else:
                holding[j] = None
        t1 = P.first_after(months[k + 1])
        before = slot_val.sum()
        for i in range(12):
            h = holding[i]
            if h is None:
                slot_val[i] *= spy.asof(t1) / spy.asof(t)
            else:
                g = sum(w * P.value(s, t1) / p0 for s, (w, p0) in h[1].items() if np.isfinite(P.value(s, t1)))
                prev = sum(w * P.value(s, t) / p0 for s, (w, p0) in h[1].items() if np.isfinite(P.value(s, t)))
                slot_val[i] *= g / prev if prev > 0 else 1.0
        rets.append(slot_val.sum() / before - 1)
    return pd.Series(rets, index=[P.first_after(m) for m in months[1:]])


def stats(r: pd.Series) -> dict:
    v = (1 + r).cumprod()
    yrs = len(r) / 12
    dd = (v / v.cummax() - 1).min()
    return {"cagr": v.iloc[-1] ** (1 / yrs) - 1, "vol": r.std() * np.sqrt(12), "maxdd": dd,
            "by_year": (1 + r).groupby(r.index.year).prod() - 1}


def momentum_picks() -> tuple[dict, dict]:
    F = pd.read_parquet(ps.LARGE_CACHE)
    R = ps.ranks(F, ["gross_profit_to_assets", "return_on_assets", "momentum_12_1"])
    F["quality"] = (R["gross_profit_to_assets"].fillna(0.5) + R["return_on_assets"].fillna(0.5)) / 2
    F["mom"] = R["momentum_12_1"]
    picks = {}
    for d, g in F.dropna(subset=["mom"]).groupby("date"):
        g = g[g["quality"] > g["quality"].quantile(0.2)]                 # drop the bottom 20% by quality
        top = g.sort_values("mom", ascending=False).head(30)
        w = np.exp(top["size"])
        picks[d] = dict(zip(top["ticker"], w / w.sum()))
    return picks, {d: 0.01 for d in picks}


def biotech_picks(data) -> tuple[dict, dict]:
    F = cb.build(data, cb.LIQ["min_dollar_volume"])
    G = F[(F["p_cash"] < 1.0) & (F["runway_m"] >= 24)]
    picks, cost = {}, {}
    for d, g in G.groupby("date"):
        picks[d] = {s: 1 / len(g) for s in g["ticker"]}
        cost[d] = float(g["cost"].mean())
    return picks, cost


def phase1(P: Prices, spy: pd.Series) -> list[str]:
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily["date"] = pd.to_datetime(daily["date"])
    L = ["## Test 2. Phase 1 quality screen, top 25, cap-weighted, no DCF, buy and hold", "",
         "| Screen date | Names priced | Top 25 cap-weighted | Top 25 equal weight | SPY | Biggest weights |", "|---|---|---|---|---|---|"]
    end = P.idx[-1]
    for f in sorted(b.RESULTS.glob("backtest_20*_ranked.csv")):
        d = pd.Timestamp(f.name.split("_")[1])
        r = pd.read_csv(f)
        r = r[r["group"] == "main"].sort_values("rank").head(25)
        t0 = P.first_after(d)
        dm = daily[daily["date"].between(t0 - pd.Timedelta(days=7), t0)].sort_values("date").drop_duplicates("ticker", keep="last").set_index("ticker")["marketcap"]
        rows = []
        for x in r.itertuples():
            sym = next((s for s in (x.ticker_now, x.ticker_then) if isinstance(s, str) and s in P.adj.columns
                        and np.isfinite(P.value(s, t0))), None)
            if sym is None:
                continue
            mc = dm.get(sym, np.nan)
            rows.append((sym, mc, P.value(s := sym, end) / P.value(sym, t0)))
        D = pd.DataFrame(rows, columns=["sym", "mcap", "growth"]).dropna()
        yrs = (end - t0).days / 365.25
        cw = np.average(D["growth"], weights=D["mcap"]) * (1 - 0.01)
        ew = D["growth"].mean() * (1 - 0.01)
        sg = spy.asof(end) / spy.asof(t0)
        top = D.sort_values("mcap", ascending=False).head(4)["sym"].tolist()
        L.append(f"| {t0:%Y-%m} | {len(D)} | {cw ** (1 / yrs) - 1:+.1%}/yr | {ew ** (1 / yrs) - 1:+.1%}/yr | "
                 f"{sg ** (1 / yrs) - 1:+.1%}/yr | {', '.join(top)} |")
    return L


def main() -> None:
    data = b.load()
    P = Prices(data)
    spy = b.yahoo("SPY")
    mp, mc = momentum_picks()
    bp, bc = biotech_picks(data)
    months = sorted(d for d in mp if d >= pd.Timestamp("2017-07-01"))
    months = months + [months[-1] + pd.DateOffset(months=m) for m in range(1, 13)
                       if P.first_after(months[-1] + pd.DateOffset(months=m)) < P.idx[-1] - pd.Timedelta(days=5)]
    mom = slot_sim(mp, months, P, spy, mc)
    bio = slot_sim(bp, months, P, spy, bc)
    ts = mom.index
    spy_r = pd.Series([spy.asof(t1) / spy.asof(t0) - 1 for t0, t1 in zip([P.first_after(months[0])] + list(ts[:-1]), ts)], index=ts)
    bar = WEIGHTS["momentum"] * mom + WEIGHTS["biotech"] * bio + WEIGHTS["spy"] * spy_r
    # skip the 12-month phase-in: the slots start in SPY
    keep = ts >= P.first_after(pd.Timestamp("2018-07-01"))
    S = {k: stats(v[keep]) for k, v in (("Barbell 70/20/10", bar), ("Momentum sleeve (cap-weighted, quality floor)", mom),
                                         ("Biotech sleeve (below net cash, 2y runway)", bio), ("SPY", spy_r))}
    lo, hi = ts[keep][0], ts[keep][-1]
    L = ["# SPY-core + right-tail barbell, and Phase 1 quality without the DCF (Sharadar, $0)", "",
         __doc__.split("\n\n")[1].replace("\n", " "), "", __doc__.split("\n\n")[2].replace("\n", " "), "",
         __doc__.split("\n\n")[3].replace("\n", " "), "",
         f"## Test 1. The barbell, {lo:%Y-%m} to {hi:%Y-%m} (after a 12-month phase-in)", "",
         "| Portfolio | Compound per year | Volatility | Worst drawdown |", "|---|---|---|---|"]
    for k, s in S.items():
        L.append(f"| {k} | {s['cagr']:+.1%} | {s['vol']:.1%} | {s['maxdd']:+.1%} |")
    yrs = sorted(set(S["SPY"]["by_year"].index))
    L += ["", "| Year | " + " | ".join(S) + " |", "|---" * (len(S) + 1) + "|"]
    for y in yrs:
        L.append(f"| {y} | " + " | ".join(f"{s['by_year'].get(y, np.nan):+.1%}" for s in S.values()) + " |")
    c = pd.concat([mom[keep], bio[keep], spy_r[keep]], axis=1, keys=["mom", "bio", "spy"]).corr()
    L += ["", f"Monthly return correlations: momentum vs biotech {c.loc['mom', 'bio']:+.2f}; biotech vs SPY "
          f"{c.loc['bio', 'spy']:+.2f}; momentum vs SPY {c.loc['mom', 'spy']:+.2f}.", ""]
    worst = bar[keep].sort_values().head(5)
    L += ["Worst months for the barbell: " + ", ".join(f"{t:%Y-%m} {v:+.1%} (SPY {spy_r[t]:+.1%})" for t, v in worst.items()) + ".", ""]
    L += phase1(P, spy)
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
