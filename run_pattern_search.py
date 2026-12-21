"""What would have beaten the market 2017-2026? A pattern search with a sealed test period.

Searching thousands of patterns over one decade finds some that look brilliant by luck. To avoid fooling
ourselves:
  - Features are point-in-time: only filings filed before each month's date, survivorship-free prices.
  - The search (feature choice, signs, weights, model fitting) uses formation months 2017-07 .. 2020-12
    only. Their 12-month returns end by 2021-12.
  - Formation months 2022-01 .. 2025-11 are sealed: each finalist is scored on them exactly once, after
    trading costs at the fund's liquidity tiers. Only those numbers count.

Universe each month: US common stocks outside financials and real estate, traded price >= $2, market
cap $50M-$10B, 30-day dollar volume >= $250k (the fund's own floor).

    python run_pattern_search.py --build      # features -> ~/.cache/sharadar/patterns.parquet (~15 min)
    python run_pattern_search.py              # search on train, one sealed test, writes results/pattern_search.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

CACHE = b.DATA / "patterns.parquet"
TINY_CACHE = b.DATA / "patterns_tiny.parquet"
LARGE_CACHE = b.DATA / "patterns_large.parquet"
OUT = b.RESULTS / "pattern_search.md"
TRAIN = (pd.Timestamp("2017-07-01"), pd.Timestamp("2020-12-01"))
TEST = (pd.Timestamp("2022-01-01"), pd.Timestamp("2025-11-01"))
MCAP, MIN_PRICE = (5e7, 1e10), 2.0
FIN = {"Financial Services", "Real Estate"}
TOP_N = 30
LIQ = json.loads((b.HERE / "paper" / "fund" / "config.json").read_text())["liquidity"]


# ---------------------------------------------------------------- features

def latest(sf, dim, lo, hi, cols):
    x = sf[(sf["dimension"] == dim) & (sf["datekey"] < hi) & (sf["datekey"] >= lo)]
    return x.sort_values("datekey").groupby("ticker").tail(1).set_index("ticker")[cols]


def build(tiny: bool = False, large: bool = False) -> None:
    """tiny=True: the listed stocks the fund's floor skips: $5M-$300M, price >= $0.50, $10k-$250k a day."""
    data = b.load()
    adj, raw, unadj, dv30 = data["adj"], data["raw"], data["unadj"], data["dv30"]
    tick = data["tickers"]
    ok = set(tick.index) if large else set(tick.index[~tick["sector"].isin(FIN)])
    cols = ["ticker", "dimension", "datekey", "netinccmn", "ncfo", "capex", "revenue", "gp", "ncfcommon", "ncfdiv",
            "sbcomp", "assets", "equity", "debt", "cashneq", "sharesbas", "shareswadil"]
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols, filters=[("dimension", "in", ["ARQ", "ART"])])
    sf = sf[sf["ticker"].isin(ok)]
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    ret = adj.pct_change(fill_method=None)
    vol = ret.rolling(252, min_periods=150).std() * np.sqrt(252)
    hi52 = adj.rolling(252, min_periods=150).max()
    rows = []
    for d in pd.date_range("2017-07-01", "2025-11-01", freq="MS"):
        i = adj.index.searchsorted(d, side="right")
        t0 = adj.index[i]
        D = pd.Timedelta
        ttm = latest(sf, "ART", d - D(days=200), d, ["netinccmn", "ncfo", "capex", "revenue", "gp", "ncfcommon",
                                                      "ncfdiv", "sbcomp"])
        prev = latest(sf, "ART", d - D(days=565), d - D(days=300), ["revenue", "netinccmn"]).add_suffix("_prev")
        bs = latest(sf, "ARQ", d - D(days=200), d, ["assets", "equity", "debt", "cashneq", "sharesbas", "shareswadil"])
        old = latest(sf, "ARQ", d - D(days=900), d - D(days=640), ["sharesbas"]).rename(columns={"sharesbas": "shares_2y"})
        f = bs.join(ttm, how="inner").join(prev).join(old)
        f = f[~f.index.duplicated()]
        f["shares"] = b.shares_used(f)
        px = raw.loc[t0].reindex(f.index)
        f["mcap"] = px * f["shares"]
        f["traded"], f["dv"] = unadj.loc[t0].reindex(f.index), dv30.loc[t0].reindex(f.index)
        if large:   # every US company over $10B, financials included (insurers, Berkshire)
            f = f[(f["mcap"] >= 1e10) & (f["traded"] >= MIN_PRICE)]
        elif tiny:
            f = f[f["mcap"].between(5e6, 3e8) & (f["traded"] >= 0.5) & f["dv"].between(1e4, LIQ["min_dollar_volume"])]
        else:
            f = f[f["mcap"].between(*MCAP) & (f["traded"] >= MIN_PRICE) & (f["dv"] >= LIQ["min_dollar_volume"])]
        m, a = f["mcap"], f["assets"].where(f["assets"] > 0)
        s = f.index
        a21, a252 = adj.iloc[max(i - 21, 0)][s], adj.iloc[max(i - 252, 0)][s]
        x = pd.DataFrame({
            "earnings_yield": f["netinccmn"] / m, "cash_flow_yield": f["ncfo"] / m,
            "free_cash_flow_yield": (f["ncfo"] + f["capex"]) / m, "book_to_price": f["equity"] / m,
            "sales_to_price": f["revenue"] / m, "return_on_assets": f["netinccmn"] / a,
            "gross_profit_to_assets": f["gp"] / a, "accruals": (f["netinccmn"] - f["ncfo"]) / a,
            "debt_to_assets": f["debt"] / a, "cash_to_price": f["cashneq"] / m,
            "buyback_yield": -f["ncfcommon"] / m, "dividend_yield": -f["ncfdiv"] / m,
            "stock_pay_to_price": f["sbcomp"] / m, "dilution_2y": f["shares"] / f["shares_2y"] - 1,
            "revenue_growth": f["revenue"] / f["revenue_prev"].where(f["revenue_prev"] > 0) - 1,
            "earnings_change": (f["netinccmn"] - f["netinccmn_prev"]) / a,
            "momentum_12_1": a21 / a252 - 1, "reversal_1m": adj.loc[t0, s] / a21 - 1,
            "volatility": vol.loc[t0, s], "near_52w_high": adj.loc[t0, s] / hi52.loc[t0, s],
            "size": np.log(m), "liquidity": np.log(f["dv"]),
        })
        x["fwd_12m"] = b.forward(adj, data["actions"], s, d, 12).reindex(s)
        x["dv"], x["date"] = f["dv"], d
        rows.append(x.replace([np.inf, -np.inf], np.nan).dropna(subset=["fwd_12m"]))
        print(d.date(), len(x), flush=True)
    pd.concat(rows).rename_axis("ticker").reset_index().to_parquet(
        LARGE_CACHE if large else TINY_CACHE if tiny else CACHE)


# ---------------------------------------------------------------- search (train only)

FEATURES = ["earnings_yield", "cash_flow_yield", "free_cash_flow_yield", "book_to_price", "sales_to_price",
            "return_on_assets", "gross_profit_to_assets", "accruals", "debt_to_assets", "cash_to_price",
            "buyback_yield", "dividend_yield", "stock_pay_to_price", "dilution_2y", "revenue_growth",
            "earnings_change", "momentum_12_1", "reversal_1m", "volatility", "near_52w_high", "size", "liquidity"]


TEXTBOOK = {"earnings_yield": 1, "free_cash_flow_yield": 1, "gross_profit_to_assets": 1, "momentum_12_1": 1,
            "dilution_2y": -1, "buyback_yield": 1, "volatility": -1}


def ranks(F: pd.DataFrame, cols) -> pd.DataFrame:
    return F.groupby("date")[cols].rank(pct=True)


def cost(dv: pd.Series) -> pd.Series:
    """Round trip. Below the fund's $250k floor: 3% a side from $100k a day, 5% below (thin stocks)."""
    tiers = LIQ["cost_tiers"]
    def one(v):
        if v < LIQ["min_dollar_volume"]:
            return 2 * (0.03 if v >= 1e5 else 0.05)
        return 2 * next(c for floor, c in tiers if v >= floor)
    return dv.map(one)


def portfolio(F: pd.DataFrame, score: pd.Series, n: int = TOP_N) -> pd.DataFrame:
    """Each month: buy the top n by score equally, hold 12 months, pay the round trip."""
    G = F.assign(score=score).dropna(subset=["score"])
    top = G.sort_values("score", ascending=False).groupby("date").head(n)
    out = top.assign(net=top["fwd_12m"] - cost(top["dv"])).groupby("date").agg(net=("net", "mean"))
    out["universe"] = F.groupby("date")["fwd_12m"].mean()
    return out


def train_metric(p: pd.DataFrame) -> float:
    """Average yearly excess over the equal-weight universe, divided by its spread across years (a crude
    information ratio on non-overlapping blocks, so overlapping months don't inflate it)."""
    ex = (p["net"] - p["universe"]).groupby(p.index.year).mean()
    return float(ex.mean() / ex.std()) if ex.std() > 0 else 0.0


def search(F: pd.DataFrame, log: list[str]) -> dict[str, pd.Series]:
    tr = F[F["date"].between(*TRAIN)]
    R = ranks(tr, FEATURES)
    tested = 0
    single = []
    for c in FEATURES:
        for sign in (1, -1):
            sc = sign * R[c]
            tested += 1
            single.append((train_metric(portfolio(tr, sc)), c, sign))
    single.sort(reverse=True)
    log += ["## Search on 2017-2020 (train only)", "", "| Feature | Direction | Train score |", "|---|---|---|"]
    best_sign = {}
    for s, c, sign in single:
        if c not in best_sign:
            best_sign[c] = (sign, s)
    for c, (sign, s) in sorted(best_sign.items(), key=lambda kv: -kv[1][1]):
        log.append(f"| {c} | {'high' if sign > 0 else 'low'} | {s:.2f} |")
    # greedy forward selection of an equal-weight rank composite, up to 6 features
    chosen, best = [], -np.inf
    while len(chosen) < 6:
        trial = []
        for c in FEATURES:
            if c in chosen:
                continue
            cols = chosen + [c]
            sc = sum(best_sign[x][0] * R[x].fillna(0.5) for x in cols) / len(cols)
            tested += 1
            trial.append((train_metric(portfolio(tr, sc)), c))
        s, c = max(trial)
        if s <= best + 0.05:
            break
        chosen.append(c)
        best = s
    # all features that individually scored well, equal weight
    good = [c for c, (sg, s) in best_sign.items() if s >= 0.5]
    log += ["", f"Greedy composite (train score {best:.2f}): " + ", ".join(
        f"{'high' if best_sign[c][0] > 0 else 'low'} {c}" for c in chosen),
            f"Broad composite (every feature scoring >= 0.5 alone): " + ", ".join(
        f"{'high' if best_sign[c][0] > 0 else 'low'} {c}" for c in good)]

    # gradient-boosted trees on all features, predicting each stock's within-month return rank
    from sklearn.ensemble import HistGradientBoostingRegressor
    y = tr.groupby("date")["fwd_12m"].rank(pct=True)
    model = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=200,
                                          random_state=0).fit(R[FEATURES], y)
    tested += 1
    log += [f"Machine-learned model: gradient-boosted trees (depth 3, 200 rounds) on all {len(FEATURES)} features.",
            "", f"Patterns tried on the training years: {tested}. Three finalists go to the sealed test.", ""]

    def make(kind):
        def score(G):
            RG = ranks(G, FEATURES)
            if kind == "greedy":
                return sum(best_sign[x][0] * RG[x].fillna(0.5) for x in chosen) / len(chosen)
            if kind == "broad":
                return sum(best_sign[x][0] * RG[x].fillna(0.5) for x in good) / max(len(good), 1)
            return pd.Series(model.predict(RG[FEATURES]), index=G.index)
        return score
    def textbook(G):   # directions fixed from published research, not fitted here
        RG = ranks(G, list(TEXTBOOK))
        return sum(sg * RG[c].fillna(0.5) for c, sg in TEXTBOOK.items()) / len(TEXTBOOK)
    return {"Greedy composite": make("greedy"), "Broad composite": make("broad"), "Machine-learned model": make("ml"),
            "Textbook factors (not fitted)": textbook}


# ---------------------------------------------------------------- sealed test

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--tiny", action="store_true", help="the listed stocks below the fund's $250k-a-day floor")
    a = ap.parse_args()
    cache = TINY_CACHE if a.tiny else CACHE
    if a.build or not cache.exists():
        build(a.tiny)
    F = pd.read_parquet(cache)
    out = OUT.with_name("pattern_search_tiny.md") if a.tiny else OUT
    bench = {s: b.yahoo(s) for s in ("IWM", "SPY")}
    log = ["# What would have beaten the market? Pattern search with a sealed test (Sharadar 2017-2026)"
           + (": tiny listed stocks" if a.tiny else ""), "",
           (f"Universe: {F.groupby('date').size().mean():.0f} tiny listed US stocks a month on average (no financials "
            "or real estate, $5M-$300M, price >= $0.50, $10k-$250k a day). Strategies buy the top "
            f"{TOP_N} each month and hold 12 months, paying 6-10% round trip (3-5% a side)." if a.tiny else
            f"Universe: {F.groupby('date').size().mean():.0f} liquid US stocks a month on average (no financials or "
            "real estate, $50M-$10B, price >= $2, >= $250k a day). Strategies buy the top "
            f"{TOP_N} each month and hold 12 months, paying the fund's round-trip costs (1-4%)."), ""]
    finalists = search(F, log)
    te = F[F["date"].between(*TEST)]

    def bench12(sym):
        px = bench[sym]
        return pd.Series({d: px.asof(d + pd.DateOffset(months=12)) / px.asof(d) - 1 for d in te["date"].unique()})
    iwm, spy = bench12("IWM"), bench12("SPY")
    log += ["## Sealed test: formation months 2022-01 to 2025-11, scored once", "",
            "| Strategy | Avg 12-month return (after costs) | vs IWM | vs SPY | Months ahead of IWM | Calendar years ahead of IWM |",
            "|---|---|---|---|---|---|"]
    for name, fn in finalists.items():
        p = portfolio(te, fn(te))
        ex = p["net"] - iwm.reindex(p.index)
        yrs = ex.groupby(p.index.year).mean()
        log.append(f"| {name} | {p['net'].mean():+.1%} | {ex.mean():+.1%} | {(p['net'] - spy.reindex(p.index)).mean():+.1%} "
                   f"| {(ex > 0).mean():.0%} | {(yrs > 0).sum()}/{len(yrs)} |")
    u = te.groupby("date")["fwd_12m"].mean()
    log += [f"| Whole universe, equal weight (no costs) | {u.mean():+.1%} | {(u - iwm.reindex(u.index)).mean():+.1%} "
            f"| {(u - spy.reindex(u.index)).mean():+.1%} | {((u - iwm.reindex(u.index)) > 0).mean():.0%} | |",
            f"| IWM | {iwm.mean():+.1%} | | | | |", f"| SPY | {spy.mean():+.1%} | | | | |", ""]
    out.write_text("\n".join(log) + "\n")
    print("\n".join(log))


if __name__ == "__main__":
    main()
