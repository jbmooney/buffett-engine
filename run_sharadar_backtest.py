"""Survivorship-free backtest of the engine's number rules on Sharadar data, 2017-2026.

What it tests (no AI: the AI reader can't be backtested honestly, because the models know how these
years turned out):
  1. Funnel: does the Partnership candidate screen (near-Graham generals + cheap-to-book with cash
     flow or capital returns) hold better forward returns and more of the eventual big winners than
     the tradeable small-cap universe it is drawn from?
  2. Fund: a mechanical version of the paper fund's rules on the strict Graham generals
     (price <= 2/3 haircut NCAV, no code flags): up to 8 at 10%, sell at haircut NCAV or after two
     years, liquidity floor and tiered costs as in paper/fund/config.json, cash in T-bills (BIL),
     delistings settled at the last trade (acquisitions) or half of it (bankruptcy and other).

Point in time: each month uses only filings with a Sharadar datekey (filing date) before the
rebalance date; prices are the close of the first trading day after it. The universe includes every
company later delisted, bankrupt or acquired.

  python run_sharadar_backtest.py            # data from ~/.cache/sharadar (the release assets)
Writes results/sharadar_backtest.md and results/sharadar_backtest_*.csv.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from buffett.graham import GENERAL_GATE, HAIRCUTS, NEAR_GATE

HERE = Path(__file__).parent
DATA = Path.home() / ".cache" / "sharadar"
RESULTS = HERE / "results"
CFG = json.loads((HERE / "paper" / "fund" / "config.json").read_text())
LIQ = CFG["liquidity"]
START, END = pd.Timestamp("2017-01-01"), pd.Timestamp("2026-12-17")
MCAP = (5e6, 2e9)                 # same band as run_deepread.build_universe
MAX_HIDDEN = 300                  # run_partnership.MAX_HIDDEN
COMMON = {"Domestic Common Stock", "Domestic Common Stock Primary Class",
          "Domestic Common Stock Secondary Class"}


# ---------------------------------------------------------------- data

def load() -> dict:
    t = pd.read_parquet(DATA / "SHARADAR_TICKERS.parquet")
    t = t[(t["table"] == "SF1") & t["category"].isin(COMMON)]
    tickers = set(t["ticker"])
    cols = ["ticker", "dimension", "datekey", "assetsc", "cashneq", "investmentsc", "receivables", "inventory",
            "liabilities", "equity", "debtc", "sharesbas", "shareswadil", "ncfo", "revenue", "ncfcommon", "ncfdiv"]
    sf = pd.read_parquet(DATA / "SHARADAR_SF1.parquet", columns=cols,
                         filters=[("dimension", "in", ["ARQ", "ART"])])
    sf = sf[sf["ticker"].isin(tickers)]
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    sep = pd.read_parquet(DATA / "SHARADAR_SEP.parquet", columns=["ticker", "date", "close", "volume", "closeadj",
                                                                  "closeunadj"],
                          filters=[("date", ">=", pd.Timestamp("2016-06-01").date())])
    sep = sep[sep["ticker"].isin(tickers)]
    sep["date"] = pd.to_datetime(sep["date"])
    adj = sep.pivot(index="date", columns="ticker", values="closeadj").sort_index()
    # Sharadar restates share counts for later splits, so market cap = split-adjusted close x shares.
    raw = sep.pivot(index="date", columns="ticker", values="close").reindex(adj.index)
    unadj = sep.pivot(index="date", columns="ticker", values="closeunadj").reindex(adj.index)
    dv = (sep["close"] * sep["volume"]).groupby([sep["date"], sep["ticker"]]).sum().unstack().reindex(adj.index)
    act = pd.read_parquet(DATA / "SHARADAR_ACTIONS.parquet")
    act["date"] = pd.to_datetime(act["date"])
    return {"tickers": t.set_index("ticker"), "sf": sf, "adj": adj, "raw": raw, "unadj": unadj,
            "dv30": dv.rolling(30, min_periods=10).mean(), "actions": act}


def yahoo(sym: str) -> pd.Series:
    from run_paper import daily
    return daily(sym, f"{START - pd.Timedelta(days=40):%Y-%m-%d}")["adjclose"]


# ---------------------------------------------------------------- point-in-time facts

def facts(sf: pd.DataFrame, d: pd.Timestamp) -> pd.DataFrame:
    """Latest quarterly balance sheet and trailing-twelve-month cash flows filed before d."""
    q = sf[(sf["dimension"] == "ARQ") & (sf["datekey"] < d) & (sf["datekey"] >= d - pd.Timedelta(days=200))]
    q = q.sort_values("datekey").groupby("ticker").tail(1).set_index("ticker")
    ttm = sf[(sf["dimension"] == "ART") & (sf["datekey"] < d) & (sf["datekey"] >= d - pd.Timedelta(days=200))]
    ttm = ttm.sort_values("datekey").groupby("ticker").tail(1).set_index("ticker")
    old = sf[(sf["dimension"] == "ARQ") & (sf["datekey"] < d - pd.Timedelta(days=640))
             & (sf["datekey"] >= d - pd.Timedelta(days=900))]
    old = old.sort_values("datekey").groupby("ticker").tail(1).set_index("ticker")
    out = q[["assetsc", "cashneq", "investmentsc", "receivables", "inventory", "liabilities", "equity", "debtc",
             "sharesbas", "shareswadil"]].copy()
    out["ocf"] = ttm["ncfo"]
    out["revenue"] = ttm["revenue"]
    out["net_issuance"] = ttm["ncfcommon"]         # issuance minus buybacks (negative = net buybacks)
    out["dividends"] = -ttm["ncfdiv"]
    out["shares_2y"] = old["sharesbas"]
    return out


def shares_used(d: pd.DataFrame) -> pd.Series:
    wd = d["shareswadil"].where((d["shareswadil"] / d["sharesbas"]).between(0.5, 3))
    return pd.concat([d["sharesbas"], wd], axis=1).max(axis=1)


def haircut_ncav(d: pd.DataFrame) -> pd.Series:
    """Graham's haircut net current assets (buffett/graham.HAIRCUTS) minus all liabilities."""
    z = lambda c: d[c].fillna(0.0)
    cash, sti = z("cashneq"), z("investmentsc")
    other = (d["assetsc"] - cash - sti - z("receivables") - z("inventory")).clip(lower=0)
    adj_ca = HAIRCUTS["cash"] * cash + HAIRCUTS["st_investments"] * sti + HAIRCUTS["receivables"] * z("receivables") \
        + HAIRCUTS["inventory"] * z("inventory") + HAIRCUTS["other_current"] * other
    return adj_ca - d["liabilities"]


def screen(f: pd.DataFrame, price: pd.Series, dv30: pd.Series, traded: pd.Series) -> pd.DataFrame:
    """buffett/graham.graham_numbers on Sharadar fields, plus the universe filters of the live engine.
    price is split-adjusted (to match Sharadar's restated share counts); traded is the price as it traded."""
    d = f.join(price.rename("price"), how="inner").join(dv30.rename("dollar_volume"), how="left") \
        .join(traded.rename("traded"), how="left")
    d["shares"] = shares_used(d)
    d["mcap"] = d["price"] * d["shares"]
    d = d[(d["traded"] >= 0.5) & d["mcap"].between(*MCAP) & (d["dollar_volume"] >= LIQ["min_dollar_volume"])]
    z = lambda c: d[c].fillna(0.0)
    cash, sti = z("cashneq"), z("investmentsc")
    d["adj_ncav"] = haircut_ncav(d)
    d["adj_ncav_ps"] = d["adj_ncav"] / d["shares"]
    d["p_ncav"] = np.where(d["adj_ncav"] > 0, d["mcap"] / d["adj_ncav"], np.nan)
    classified = d["assetsc"].notna() & (d["assetsc"] > 0)
    burn = (-d["ocf"]).clip(lower=0)
    months = np.where(burn > 0, (d["adj_ncav"] - d["mcap"]) / (burn / 12), np.inf)
    flags = (months < 24) | (z("debtc") > cash + sti) | (d["shares"] / d["shares_2y"] - 1 > 0.20) \
        | (z("net_issuance") > 0.10 * d["mcap"]) | ~(d["revenue"] > 0)
    d["flagged"] = flags
    d["general"] = classified & (d["p_ncav"] <= GENERAL_GATE)
    d["near_general"] = classified & (d["p_ncav"] <= NEAR_GATE)
    d["returns_capital"] = (z("net_issuance") < 0) | (z("dividends") > 0)
    book_ok = (d["equity"] > d["mcap"]) & ((d["ocf"] > 0) | d["returns_capital"]) & ~d["near_general"]
    hidden = d[book_ok].assign(pb=lambda x: x["mcap"] / x["equity"]).nsmallest(MAX_HIDDEN, "pb").index
    d["hidden"] = d.index.isin(hidden)
    d["candidate"] = d["near_general"] | d["hidden"]
    return d


# ---------------------------------------------------------------- delistings and forward returns

def exit_value(sym: str, adj: pd.DataFrame, act: pd.DataFrame, upto: pd.Timestamp) -> tuple[float, pd.Timestamp, str]:
    """(adjusted price, date, how) of the last trade if sym stopped trading before upto; else NaN."""
    s = adj[sym].loc[:upto].dropna()
    if s.empty:
        return np.nan, pd.NaT, ""
    last = s.index[-1]
    if last >= adj.index[adj.index <= upto][-1] - pd.Timedelta(days=10):
        return np.nan, pd.NaT, ""
    a = act[(act["ticker"] == sym) & (act["date"] >= last - pd.Timedelta(days=30))
            & (act["date"] <= last + pd.Timedelta(days=60))]["action"]
    if a.isin(["acquisitionby", "mergerfrom", "acquisitioncash", "acquisitionstock"]).any():
        return float(s.iloc[-1]), last, "acquired"
    if a.isin(["tickerchangeto", "exchangeto", "relation"]).any() and not a.isin(["bankruptcyliquidation"]).any():
        return float(s.iloc[-1]), last, "renamed/moved"
    return 0.5 * float(s.iloc[-1]), last, "delisted (half of last trade)"


def forward(adj: pd.DataFrame, act: pd.DataFrame, syms, d0: pd.Timestamp, months: int) -> pd.Series:
    """Total return from the first close after d0 to `months` later; delisted names settled by exit_value."""
    i0 = adj.index.searchsorted(d0, side="right")
    if i0 >= len(adj):
        return pd.Series(dtype=float)
    t0, t1 = adj.index[i0], d0 + pd.DateOffset(months=months)
    if t1 > adj.index[-1]:
        return pd.Series(dtype=float)
    syms = [x for x in syms if x in adj.columns]
    p0 = adj.loc[t0, syms]
    p1 = adj.loc[:t1].iloc[-1][syms]
    out = p1 / p0 - 1
    for s in out[out.isna() & p0.notna()].index:
        v, _, _ = exit_value(s, adj, act, t1)
        out[s] = v / p0[s] - 1 if np.isfinite(v) else np.nan
    return out


# ---------------------------------------------------------------- 1. funnel

def funnel(data: dict, dates) -> pd.DataFrame:
    rows = []
    for d in dates:
        i = data["adj"].index.searchsorted(d, side="right")
        if i >= len(data["adj"]):
            break
        t0 = data["adj"].index[i]
        sc = screen(facts(data["sf"], d), data["raw"].loc[t0].dropna(), data["dv30"].loc[t0], data["unadj"].loc[t0])
        fw = forward(data["adj"], data["actions"], sc.index, d, 12)
        if fw.empty:
            continue
        sc = sc.join(fw.rename("fwd12"))
        sc = sc[sc["fwd12"].notna()]
        win = sc["fwd12"] >= sc["fwd12"].quantile(0.9)
        for name, m in [("universe", pd.Series(True, index=sc.index)), ("candidates", sc["candidate"]),
                        ("near_general", sc["near_general"]), ("hidden_asset", sc["hidden"]),
                        ("general_unflagged", sc["general"] & ~sc["flagged"])]:
            x = sc.loc[m, "fwd12"]
            rows.append({"date": d, "set": name, "n": len(x), "mean": x.mean(), "median": x.median(),
                         "lost_30": (x <= -0.3).mean(), "winners_caught": (win & m).sum() / max(win.sum(), 1),
                         "share_of_universe": m.mean()})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 2. fund

def cost_rate(dv: float) -> float:
    if not np.isfinite(dv):
        return LIQ["cost_tiers"][-1][1]
    return next(c for floor, c in LIQ["cost_tiers"] if dv >= floor)


def fund(data: dict, dates, bil: pd.Series, cushion: str | None = None,
         drop: float = 0.15) -> tuple[pd.Series, pd.DataFrame]:
    """Mechanical strict-Graham generals. cushion (backlog item 30, the melting ice cube): at each monthly
    rebalance re-compute each holding's haircut NCAV per share from the latest 10-Q.
      None       sell target frozen at entry (the live rule)
      "sell"     sell if NCAV per share has fallen more than `drop` since entry
      "retarget" move the sell target to the latest NCAV per share (up or down)"""
    adj, raw, dv30, act = data["adj"], data["raw"], data["dv30"], data["actions"]
    days = adj.index[(adj.index >= dates[0])]
    bil = bil.reindex(days).ffill()
    cash, pos, trades, nav, banned = 100_000.0, {}, [], {}, {}
    rebal = {adj.index[adj.index.searchsorted(d, side="right")]: d for d in dates
             if adj.index.searchsorted(d, side="right") < len(adj)}
    prev = None
    for t in days:
        if prev is not None:
            cash *= bil[t] / bil[prev]
        # sells: target reached, two years, or delisted
        for s, p in list(pos.items()):
            px = adj.at[t, s] if s in adj.columns else np.nan
            why, rate = None, 0.0
            if not np.isfinite(px):
                v, last, how = exit_value(s, adj, act, t)
                if np.isfinite(v):
                    px, why = v, f"{how} {last:%Y-%m-%d}"   # settled in cash, no trading cost
            elif px >= p["target_adj"]:
                why, rate = "reached haircut NCAV", cost_rate(dv30.at[t, s])
            elif t - p["date"] >= pd.Timedelta(days=730):
                why, rate = "two years", cost_rate(dv30.at[t, s])
            if why:
                gross = p["units"] * px
                cash += gross * (1 - rate)
                trades.append({"date": t, "symbol": s, "side": "sell", "dollars": gross, "return": px / p["entry_adj"] - 1,
                               "reason": why})
                del pos[s]
        value = cash + sum(p["units"] * (adj.at[t, s] if np.isfinite(adj.at[t, s]) else p["last"])
                           for s, p in pos.items())
        for s, p in pos.items():
            if np.isfinite(adj.at[t, s]):
                p["last"] = adj.at[t, s]
        if t in rebal and cushion and pos:
            f = facts(data["sf"], rebal[t])
            f = f[f.index.isin(list(pos))]
            now = (haircut_ncav(f) / shares_used(f)).dropna()
            for s, ncav_ps in now.items():
                p = pos[s]
                if not (np.isfinite(adj.at[t, s]) and np.isfinite(raw.at[t, s])):
                    continue
                ncav_adj = ncav_ps * adj.at[t, s] / raw.at[t, s]
                if cushion == "retarget":
                    p["target_adj"] = ncav_adj
                elif ncav_adj < (1 - drop) * p["ncav_entry_adj"]:
                    gross = p["units"] * adj.at[t, s]
                    cash += gross * (1 - cost_rate(dv30.at[t, s]))
                    trades.append({"date": t, "symbol": s, "side": "sell", "dollars": gross,
                                   "return": adj.at[t, s] / p["entry_adj"] - 1,
                                   "reason": f"cushion fell {ncav_adj / p['ncav_entry_adj'] - 1:.0%}"})
                    del pos[s]
                    banned[s] = t + pd.Timedelta(days=365)   # like the live one-year bar after a thesis break
        if t in rebal and len(pos) < 7:
            d = rebal[t]
            sc = screen(facts(data["sf"], d), raw.loc[t].dropna(), dv30.loc[t], data["unadj"].loc[t])
            buys = sc[sc["general"] & ~sc["flagged"] & ~sc.index.isin(list(pos))
                      & ~sc.index.isin([b for b, until in banned.items() if until > t])].sort_values("p_ncav")
            for s, r in buys.iterrows():
                if len(pos) >= 7:   # 10% each, generals capped at 70% of the fund
                    break
                # 10% of the fund, never more than 10% of a day's trading
                amt = min(0.10 * value, cash, r["dollar_volume"] * LIQ["max_share_of_volume"])
                if amt < 0.005 * value:
                    continue
                rate = cost_rate(r["dollar_volume"])
                units = amt / (1 + rate) / adj.at[t, s]
                cash -= amt
                ratio = adj.at[t, s] / raw.at[t, s]
                pos[s] = {"units": units, "entry_adj": adj.at[t, s], "target_adj": r["adj_ncav_ps"] * ratio,
                          "ncav_entry_adj": r["adj_ncav_ps"] * ratio,
                          "date": t, "last": adj.at[t, s]}
                trades.append({"date": t, "symbol": s, "side": "buy", "dollars": amt, "return": np.nan,
                               "reason": f"price/haircut NCAV {r['p_ncav']:.2f}"})
        nav[t] = cash + sum(p["units"] * p["last"] for p in pos.values())
        prev = t
    return pd.Series(nav), pd.DataFrame(trades)


# ---------------------------------------------------------------- report

def cagr(s: pd.Series) -> float:
    s = s.dropna()
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    return (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1


def maxdd(s: pd.Series) -> float:
    return float((s / s.cummax() - 1).min())


def main() -> None:
    data = load()
    dates = pd.date_range(START, END, freq="MS")
    print("funnel ...", flush=True)
    fn = funnel(data, dates)
    fn.to_csv(RESULTS / "sharadar_backtest_funnel.csv", index=False)
    print("fund ...", flush=True)
    bench = {s: yahoo(s) for s in ["SPY", "IWM", "IWC", "BIL"]}
    nav, trades = fund(data, dates, bench["BIL"])
    trades.to_csv(RESULTS / "sharadar_backtest_trades.csv", index=False)
    pd.DataFrame({"fund": nav}).to_csv(RESULTS / "sharadar_backtest_nav.csv")

    agg = fn.groupby("set").agg(months=("date", "nunique"), avg_n=("n", "mean"), mean_12m=("mean", "mean"),
                                median_12m=("median", "mean"), lost_30=("lost_30", "mean"),
                                winners_caught=("winners_caught", "mean"), share=("share_of_universe", "mean"))
    agg["winner_lift"] = agg["winners_caught"] / agg["share"]
    sells = trades[trades["side"] == "sell"]
    t0, t1 = nav.index[0], nav.index[-1]
    perf = {"Fund (mechanical generals)": nav}
    for s, px in bench.items():
        px = px.reindex(nav.index).ffill()
        perf[s] = 100_000 * px / px.iloc[0]
    lines = [f"# Sharadar backtest of the number rules, {t0:%Y-%m-%d} to {t1:%Y-%m-%d}", "",
             "Survivorship-free: every company later delisted, bankrupt or acquired is included. No AI.", "",
             "## 1. Funnel: 12-month forward returns, averaged over monthly screens", "",
             "| Set | Avg names | Mean | Median | Lost >30% | Top-10% winners caught | Share of universe | Winner lift |",
             "|---|---|---|---|---|---|---|---|"]
    for k, r in agg.iterrows():
        lines.append(f"| {k} | {r.avg_n:,.0f} | {r.mean_12m:+.1%} | {r.median_12m:+.1%} | {r.lost_30:.0%} | "
                     f"{r.winners_caught:.0%} | {r.share:.0%} | {r.winner_lift:.2f}x |")
    lines += ["", "Winner lift above 1 means the set holds more than its share of the universe's eventual top-10% names.",
              "", "## 2. Mechanical fund on strict Graham generals (no AI reading)", "",
              "| | CAGR | Total | Worst drop |", "|---|---|---|---|"]
    for k, s in perf.items():
        lines.append(f"| {k} | {cagr(s):+.1%} | {s.iloc[-1] / s.iloc[0] - 1:+.0%} | {maxdd(s):.0%} |")
    if len(sells):
        lines += ["", f"Closed positions: {len(sells)}; hit rate {(sells['return'] > 0).mean():.0%}; "
                  f"average {sells['return'].mean():+.1%}; lost >30%: {(sells['return'] <= -0.3).mean():.0%}; "
                  f"by reason: {sells['reason'].str.split(' ').str[0].value_counts().to_dict()}"]
    (RESULTS / "sharadar_backtest.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
