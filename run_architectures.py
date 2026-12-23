"""Four architectures against SPY, as a real $100k portfolio, with a sealed test (Jonathan, 21 Dec 2026).

Rules every architecture obeys (Jonathan's four structural fixes):
  1. Money not in a position sits in SPY (never T-bills). Moves into and out of SPY cost 0.05% a side.
  2. Large-cap sleeves are cap-weighted (Sharadar DAILY market cap the day before the trade).
  3. One portfolio, simulated day by day from $100k: each holding is a number of units valued at Sharadar's
     total-return close (closeadj); trades fill at the close of the first trading day after the decision date,
     using only prices up to the previous close and filings with a datekey before the decision date; costs per
     side by 30-day dollar volume: >= $100M 0.10%, >= $5M 0.5%, >= $1M 1%, below 2% (the fund's tiers plus a
     megacap tier); a delisted holding is settled at its last trade (acquisitions) or half of it (everything
     else) and the cash goes to SPY. Trades smaller than 0.5% of the portfolio in names already held are
     skipped (drift band).
  4. Variants are chosen on 2017-2020 only (best compound growth per architecture), then every variant is
     scored on 2021-2025 once. Each window starts from $100k in SPY and builds its first portfolio on day one.
     Nothing here uses trap_score.

Architectures and their pre-committed variants:
  A  Right-tail barbell. Core: $10B+ US common stocks, drop the bottom 20% by quality (average rank of gross
     profit/assets and ROA), top N by 12-1 momentum, cap-weighted, rebalanced monthly. Sleeve: biotechs
     (SIC 2834/2835/2836/8731) priced below net cash (cash + short-term investments - all liabilities), runway
     2+ years, traded >= $1 and >= $250k a day, no reverse split in the last 2 years; 1.25% of the portfolio
     each, cheapest to cash first; each held at least 12 months, then sold at a monthly review if it no longer
     qualifies; never rebalanced (the right tail is left to run). No AI filter. Empty sleeve slots sit in SPY.
       A1 core 80% top 30, sleeve up to 20% (16 names); A2 core 70% top 25, sleeve up to 30% (24 names).
  B  Panic-only value. 100% SPY until SPY's total-return drawdown from its 252-day high reaches 15%; on each
     such day, buy watchlist names (run_value_watchlist rules: steady business, market cap at or below
     OE/10% + net cash; no tech, financials, real estate or airlines; >= $250k a day) at 5% each, cheapest first,
     up to 60% in total. Sell when market cap reaches the middle value (OE/8% + net cash) or at the time stop.
       B1 18-month stop; B2 12-month stop; B3 = B1 plus a second trigger: the count of qualifying watchlist
       names above the 90th percentile of its own earlier monthly counts (at least 12 months of history).
  C  No-DCF compounders. Phase 1 quality top N of the S&P 500 as screened each 31 March from EDGAR
     (run_arch_phase1.py, point in time, survivorship-free), cap-weighted, bought the first trading day of
     April, rebalanced yearly. C1 top 25; C2 top 15.
  D  Trend-filtered concentration. $10B+ universe; score = rank(gross profit/assets) + rank(change in ROIC over
     the last four quarters) + rank(12-1 momentum); top N, cap-weighted, monthly; a name below its 200-day
     average is not bought (its weight sits in SPY). D1 top 20; D2 top 15; D3 top 20 and a holding that closes
     below its 200-day average is sold the next day (re-entry at the next monthly rebalance).

"Without the top stock": the stock that made the most dollars in that window is removed from the universe and
the window is run again (the next-ranked name takes its place).

  python run_arch_phase1.py         # once: point-in-time Phase 1 screens for C (EDGAR)
  python run_architectures.py       # writes results/architectures.md and results/arch/*.csv
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "architectures.md"
ARCH = b.RESULTS / "arch"
WINDOWS = {"train": (pd.Timestamp("2017-01-01"), pd.Timestamp("2020-12-31")),
           "test": (pd.Timestamp("2021-01-01"), pd.Timestamp("2025-12-31"))}
TIERS = [(1e8, 0.001), (5e6, 0.005), (1e6, 0.01), (0, 0.02)]
SPY_COST = 0.0005
BAND = 0.005
START_CASH = 100_000.0
BIO_SIC = {2834, 2835, 2836, 8731}
EXCL_SECTORS = {"Financial Services", "Real Estate", "Technology"}
_CACHE: dict = {}          # signals by (kind, date), shared by every variant


def cached(kind, d, fn, D):
    if (kind, d) not in _CACHE:
        _CACHE[(kind, d)] = fn(D, d)
    return _CACHE[(kind, d)]


def side_cost(dv: float) -> float:
    if not np.isfinite(dv):
        return TIERS[-1][1]
    return next(c for floor, c in TIERS if dv >= floor)


# ---------------------------------------------------------------- data

def load() -> dict:
    tk = pd.read_parquet(b.DATA / "SHARADAR_TICKERS.parquet")
    tk = tk[(tk["table"] == "SF1") & tk["category"].isin(b.COMMON)].drop_duplicates("ticker").set_index("ticker")
    sep = pd.read_parquet(b.DATA / "SHARADAR_SEP.parquet", columns=["ticker", "date", "close", "volume", "closeadj",
                                                                    "closeunadj"],
                          filters=[("date", ">=", pd.Timestamp("2015-06-01").date())])
    sep = sep[sep["ticker"].isin(tk.index)]
    sep["date"] = pd.to_datetime(sep["date"])
    adj = sep.pivot(index="date", columns="ticker", values="closeadj").sort_index()
    raw = sep.pivot(index="date", columns="ticker", values="close").reindex(adj.index)
    unadj = sep.pivot(index="date", columns="ticker", values="closeunadj").reindex(adj.index)
    dv = (sep["close"] * sep["volume"]).groupby([sep["date"], sep["ticker"]]).sum().unstack().reindex(adj.index)
    del sep
    daily = pd.read_parquet(b.DATA / "SHARADAR_DAILY.parquet", columns=["ticker", "date", "marketcap"])
    daily = daily[daily["ticker"].isin(tk.index)]
    daily["date"] = pd.to_datetime(daily["date"])
    mcap = daily.pivot(index="date", columns="ticker", values="marketcap").reindex(adj.index) * 1e6
    del daily
    act = pd.read_parquet(b.DATA / "SHARADAR_ACTIONS.parquet")
    act["date"] = pd.to_datetime(act["date"])
    cols = ["ticker", "dimension", "calendardate", "datekey", "assetsc", "cashneq", "investmentsc", "receivables",
            "inventory", "liabilities", "equity", "debtc", "sharesbas", "shareswadil", "ncfo", "revenue", "ncfcommon",
            "ncfdiv", "gp", "netinccmn", "assets", "roic", "netinc", "opinc", "depamor", "capex", "debt"]
    sf = pd.read_parquet(b.DATA / "SHARADAR_SF1.parquet", columns=cols,
                         filters=[("dimension", "in", ["ARQ", "ART", "ARY"])])
    sf = sf[sf["ticker"].isin(tk.index)]
    sf["datekey"] = pd.to_datetime(sf["datekey"])
    sf["calendardate"] = pd.to_datetime(sf["calendardate"])
    from run_paper import daily as yahoo_daily
    spy = yahoo_daily("SPY", "2015-01-01")["adjclose"]
    spy = spy.reindex(adj.index).ffill()
    return {"tickers": tk, "adj": adj, "raw": raw, "unadj": unadj, "dv30": dv.rolling(30, min_periods=10).mean(),
            "mcap": mcap, "actions": act, "sf": sf, "spy": spy}


def latest(sf, dim, lo, hi, cols):
    x = sf[(sf["dimension"] == dim) & (sf["datekey"] < hi) & (sf["datekey"] >= lo)]
    return x.sort_values("datekey").groupby("ticker").tail(1).set_index("ticker")[cols]


def month_starts(lo, hi):
    return list(pd.date_range(lo, hi, freq="MS"))


# ---------------------------------------------------------------- signals (each uses data before decision date d)

def large_signals(D: dict, d: pd.Timestamp) -> pd.DataFrame:
    """$10B+ names with quality, ROIC trend, 12-1 momentum and 200-day trend, as of the close before d."""
    adj, idx = D["adj"], D["adj"].index
    i = idx.searchsorted(d) - 1                       # last close strictly before d
    mc = D["mcap"].iloc[i]
    traded = D["unadj"].iloc[i]
    names = mc[(mc >= 1e10) & (traded >= 2)].index
    Dt = pd.Timedelta
    sf = D["sf"]
    ttm = latest(sf, "ART", d - Dt(days=200), d, ["gp", "netinccmn", "roic"])
    prev = latest(sf, "ART", d - Dt(days=565), d - Dt(days=300), ["roic"]).rename(columns={"roic": "roic_prev"})
    bs = latest(sf, "ARQ", d - Dt(days=200), d, ["assets"])
    f = pd.DataFrame(index=names).join(ttm).join(prev).join(bs)
    a = f["assets"].where(f["assets"] > 0)
    f["gpa"] = f["gp"] / a
    f["roa"] = f["netinccmn"] / a
    f["roic_trend"] = f["roic"] - f["roic_prev"]
    f["mom"] = adj.iloc[i - 21].reindex(names) / adj.iloc[i - 252].reindex(names) - 1
    ma200 = adj.iloc[i - 199:i + 1][names].mean()
    f["above_200"] = adj.iloc[i][names] > ma200
    f["mcap"] = mc[names]
    return f


def biotech_signals(D: dict, d: pd.Timestamp) -> pd.DataFrame:
    idx = D["adj"].index
    i = idx.searchsorted(d) - 1
    tk = D["tickers"]
    bio = tk.index[tk["siccode"].isin(BIO_SIC)]
    f = b.facts(D["sf"], d)
    f = f[f.index.isin(bio) & ~f.index.duplicated()].copy()
    f["shares"] = b.shares_used(f)
    f["mcap"] = D["raw"].iloc[i].reindex(f.index) * f["shares"]
    f["traded"] = D["unadj"].iloc[i].reindex(f.index)
    f["dv"] = D["dv30"].iloc[i].reindex(f.index)
    net = f["cashneq"].fillna(0) + f["investmentsc"].fillna(0) - f["liabilities"].fillna(0)
    f["p_cash"] = np.where(net > 0, f["mcap"] / net, np.nan)
    burn = (-f["ocf"]).clip(lower=0)
    f["runway_m"] = np.where(burn > 0, net / (burn / 12), np.inf)
    act = D["actions"]
    rs = act[(act["action"] == "split") & (act["value"] < 1) & (act["date"] < d) & (act["date"] >= d - pd.Timedelta(days=730))]
    f["rsplit"] = f.index.isin(set(rs["ticker"]))
    ok = (f["traded"] >= 1) & (f["dv"] >= 250_000) & (f["mcap"] > 0) & (f["p_cash"] < 1) & (f["runway_m"] >= 24) & ~f["rsplit"]
    return f[ok].sort_values("p_cash")


def watchlist_values(D: dict, d: pd.Timestamp) -> pd.DataFrame:
    """run_value_watchlist.py rules from annual (ARY) filings with datekey before d: low and middle values."""
    tk = D["tickers"]
    ok = tk.index[~tk["sector"].isin(EXCL_SECTORS) & ~tk["industry"].fillna("").str.contains("Airline")]
    sf = D["sf"]
    y = sf[(sf["dimension"] == "ARY") & (sf["datekey"] < d) & sf["ticker"].isin(ok)]
    y = y.sort_values(["ticker", "calendardate", "datekey"]).drop_duplicates(["ticker", "calendardate"], keep="last")
    y = y.groupby("ticker").tail(5)
    rows = {}
    for t, g in y.groupby("ticker"):
        if len(g) < 4 or g["calendardate"].iloc[-1] < d - pd.Timedelta(days=550):
            continue
        rev, ni = g["revenue"].values, g["netinc"].values
        if np.any(~np.isfinite(rev)) or np.any(rev <= 0) or np.any(~(ni > 0)):
            continue
        if np.any(rev[1:] / rev[:-1] - 1 < -0.10):
            continue
        om = g["opinc"].values / rev
        if not np.all(np.isfinite(om)) or np.std(om) >= 0.05:
            continue
        oe = np.median(g["netinc"].values + g["depamor"].fillna(0).values - g["capex"].fillna(0).abs().values)
        if not oe > 0:
            continue
        last = g.iloc[-1]
        net_cash = (last["cashneq"] if pd.notna(last["cashneq"]) else 0) + \
            (last["investmentsc"] if pd.notna(last["investmentsc"]) else 0) - (last["debt"] if pd.notna(last["debt"]) else 0)
        rows[t] = {"low": oe / 0.10 + net_cash, "mid": oe / 0.08 + net_cash}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["low", "mid"])


# ---------------------------------------------------------------- simulator

@dataclass
class Book:
    units: dict = field(default_factory=dict)       # sym -> units of closeadj
    entry: dict = field(default_factory=dict)       # sym -> (date, extra info)
    spy_units: float = 0.0


class Sim:
    def __init__(self, D: dict, exclude: set | None = None):
        self.D = D
        self.adj = D["adj"]
        self.idx = D["adj"].index
        self.spy = D["spy"]
        self.exclude = exclude or set()
        self._exit = {}

    def exit_info(self, s):
        if s not in self._exit:
            v, last, how = b.exit_value(s, self.adj, self.D["actions"], self.idx[-1])
            self._exit[s] = (v, last)
        return self._exit[s]

    def px(self, s, i):
        p = self.adj[s].iat[i]
        if np.isfinite(p):
            return p
        v, last = self.exit_info(s)
        col = self.adj[s].iloc[:i + 1].dropna()
        return col.iloc[-1] if len(col) else np.nan

    def run(self, strat, lo, hi):
        idx = self.idx
        i0, i1 = idx.searchsorted(lo), idx.searchsorted(hi, side="right") - 1
        bk = Book()
        bk.spy_units = START_CASH * (1 - SPY_COST) / self.spy.iat[i0]
        nav, pnl = [], {}
        strat.reset()
        prev_px = {}
        for i in range(i0, i1 + 1):
            t = idx[i]
            # delistings: settle at exit value into SPY on the first day after the last trade
            for s in list(bk.units):
                v, last = self.exit_info(s)
                if np.isfinite(v) and t > last:
                    p0 = prev_px.get(s, v)
                    pnl[s] = pnl.get(s, 0) + bk.units[s] * (v - p0)
                    bk.spy_units += bk.units[s] * v * (1 - SPY_COST) / self.spy.iat[i]
                    del bk.units[s]
                    bk.entry.pop(s, None)
            # P&L attribution for the day
            for s, u in bk.units.items():
                p = self.px(s, i)
                pnl[s] = pnl.get(s, 0) + u * (p - prev_px.get(s, p))
                prev_px[s] = p
            val = {s: u * self.px(s, i) for s, u in bk.units.items()}
            total = sum(val.values()) + bk.spy_units * self.spy.iat[i]
            tgt = strat.targets(self, bk, i, total, val)
            if tgt is not None:
                tgt = {s: w for s, w in tgt.items() if s not in self.exclude and w > 0}
                cost = 0.0
                spy_val = bk.spy_units * self.spy.iat[i]
                for s in set(tgt) | set(bk.units):
                    p = self.px(s, i)
                    if not np.isfinite(p) or p <= 0:
                        continue
                    cur = val.get(s, 0.0)
                    want = tgt.get(s, 0.0) * total
                    delta = want - cur
                    if s in bk.units and want > 0 and abs(delta) < BAND * total:
                        continue
                    c = abs(delta) * side_cost(self.D["dv30"][s].iat[i - 1])
                    cost += c
                    spy_val -= delta
                    u = want / p
                    if u > 0:
                        if s not in bk.units:
                            bk.entry[s] = t
                            prev_px[s] = p
                        bk.units[s] = u
                    else:
                        bk.units.pop(s, None)
                        bk.entry.pop(s, None)
                spy_trade = abs(spy_val - bk.spy_units * self.spy.iat[i])
                spy_val -= cost + spy_trade * SPY_COST
                bk.spy_units = spy_val / self.spy.iat[i]
                total = sum(u * self.px(s, i) for s, u in bk.units.items()) + spy_val
            nav.append(total)
        return pd.Series(nav, index=idx[i0:i1 + 1]), pd.Series(pnl).sort_values(ascending=False)


# ---------------------------------------------------------------- strategies

class Strategy:
    name = ""

    def reset(self):
        self.last_month = None

    def new_month(self, sim, i):
        t = sim.idx[i]
        m = (t.year, t.month)
        if m != self.last_month:
            self.last_month = m
            return pd.Timestamp(t.year, t.month, 1)
        return None


def cap_weights(f: pd.DataFrame, n: int, key: str, exclude: set) -> dict:
    top = f[~f.index.isin(exclude)].dropna(subset=[key]).sort_values(key, ascending=False).head(n)
    return (top["mcap"] / top["mcap"].sum()).to_dict()


class Barbell(Strategy):
    def __init__(self, name, core_w, n, sleeve_w):
        self.name, self.core_w, self.n, self.sleeve_w = name, core_w, n, sleeve_w
        self.slot = 0.0125
        self.cache = {}

    def targets(self, sim, bk, i, total, val):
        d = self.new_month(sim, i)
        if d is None:
            return None
        D = sim.D
        f, bio = cached("L", d, large_signals, D), cached("B", d, biotech_signals, D)
        q = (f["gpa"].rank(pct=True).fillna(0.5) + f["roa"].rank(pct=True).fillna(0.5)) / 2
        f = f[q > q.quantile(0.2)]
        core = {s: self.core_w * w for s, w in cap_weights(f, self.n, "mom", sim.exclude).items()}
        bio = bio[~bio.index.isin(sim.exclude)]
        held = {s for s in bk.units if s in self.bio_names}
        keep = set()
        for s in held:
            if (sim.idx[i] - bk.entry[s]).days < 365 or s in bio.index:
                keep.add(s)
        slots = int(round(self.sleeve_w / self.slot)) - len(keep)
        new = [s for s in bio.index if s not in keep and s not in core][:max(slots, 0)]
        self.bio_names |= set(new)
        out = dict(core)
        for s in keep:
            out[s] = val.get(s, 0.0) / total           # left to run, never rebalanced
        for s in new:
            out[s] = self.slot
        over = sum(out.values()) - 1
        if over > 0:                                    # sleeve has outgrown its room: shrink the core
            for s in core:
                out[s] *= max(0.0, 1 - over / self.core_w)
        return out

    def reset(self):
        super().reset()
        self.bio_names = set()


class PanicValue(Strategy):
    def __init__(self, name, stop_months, count_trigger=False):
        self.name, self.stop, self.count_trigger = name, stop_months, count_trigger
        self.size, self.cap = 0.05, 0.60
        self.cache = {}
        self.counts = {}

    def reset(self):
        super().reset()
        self.mid = {}

    def table(self, sim, d):
        return cached("W", d, watchlist_values, sim.D)

    def targets(self, sim, bk, i, total, val):
        D, t = sim.D, sim.idx[i]
        d = pd.Timestamp(t.year, t.month, 1)
        W = self.table(sim, d)
        mc = D["mcap"].iloc[i - 1]
        dv = D["dv30"].iloc[i - 1]
        out, changed = {s: v / total for s, v in val.items()}, False
        for s in list(out):                              # exits
            months = (t - bk.entry[s]).days / 30.44
            if (np.isfinite(mc.get(s, np.nan)) and mc[s] >= self.mid[s]) or months >= self.stop:
                out.pop(s)
                changed = True
        spy = sim.spy
        dd = spy.iat[i - 1] / spy.iloc[max(0, i - 252):i].max() - 1
        cheap = W.join(mc.rename("mc")).join(dv.rename("dv"))
        cheap = cheap[(cheap["mc"] <= cheap["low"]) & (cheap["dv"] >= 250_000) & ~cheap.index.isin(sim.exclude)]
        trig = dd <= -0.15
        if self.count_trigger:
            key = (t.year, t.month)
            hist = [c for k, c in self.counts.items() if k < key]
            if key not in self.counts:
                self.counts[key] = len(cheap)
            if len(hist) >= 12 and len(cheap) > np.quantile(hist, 0.9):
                trig = True
        if trig and len(cheap):
            room = self.cap - sum(out.values())
            for s in (cheap["mc"] / cheap["low"]).sort_values().index:
                if room < self.size - 1e-9:
                    break
                if s in out:
                    continue
                out[s] = self.size
                self.mid[s] = cheap.at[s, "mid"]
                room -= self.size
                changed = True
        return out if changed else None


class Compounders(Strategy):
    def __init__(self, name, n):
        self.name, self.n = name, n
        self.screens = {}
        for y in range(2017, 2026):
            p = ARCH / f"phase1_{y}.csv"
            if p.exists():
                self.screens[y] = pd.read_csv(p)

    def reset(self):
        super().reset()
        self.done = set()

    def targets(self, sim, bk, i, total, val):
        t = sim.idx[i]
        y = t.year if t.month >= 4 else t.year - 1     # screen of 31 March, traded from April
        if y in self.done or y not in self.screens:
            return None
        self.done.add(y)
        g = self.screens[y].dropna(subset=["sharadar"])
        mc = sim.D["mcap"].iloc[i - 1]
        g = g[~g["sharadar"].isin(sim.exclude) & g["sharadar"].isin(sim.adj.columns)]
        g = g[g["sharadar"].map(lambda s: np.isfinite(mc.get(s, np.nan)) and np.isfinite(sim.adj[s].iat[i - 1]))]
        top = g.sort_values("rank").head(self.n)
        w = mc[top["sharadar"]]
        return (w / w.sum()).to_dict()


class TrendConcentration(Strategy):
    def __init__(self, name, n, daily_exit=False):
        self.name, self.n, self.daily_exit = name, n, daily_exit
        self.cache = {}

    def targets(self, sim, bk, i, total, val):
        d = self.new_month(sim, i)
        if d is None:
            if not self.daily_exit or not bk.units:
                return None
            adj = sim.adj
            out, changed = {s: v / total for s, v in val.items()}, False
            for s in list(out):
                col = adj[s].iloc[i - 200:i]
                if col.notna().sum() >= 150 and adj[s].iat[i - 1] < col.mean():
                    out.pop(s)
                    changed = True
            return out if changed else None
        f = cached("L", d, large_signals, sim.D)
        f = f.assign(score=f["gpa"].rank(pct=True).fillna(0.5) + f["roic_trend"].rank(pct=True).fillna(0.5)
                     + f["mom"].rank(pct=True))
        f = f[~f.index.isin(sim.exclude)].dropna(subset=["mom"]).sort_values("score", ascending=False).head(self.n)
        w = f["mcap"] / f["mcap"].sum()
        return w[f["above_200"]].to_dict()


def variants():
    return {
        "A": [Barbell("A1 core 80% top 30 + biotech 20%", 0.80, 30, 0.20),
              Barbell("A2 core 70% top 25 + biotech 30%", 0.70, 25, 0.30)],
        "B": [PanicValue("B1 SPY -15% trigger, 18-month stop", 18),
              PanicValue("B2 SPY -15% trigger, 12-month stop", 12),
              PanicValue("B3 B1 + watchlist-count trigger", 18, count_trigger=True)],
        "C": [Compounders("C1 Phase 1 top 25 cap-weighted", 25), Compounders("C2 Phase 1 top 15 cap-weighted", 15)],
        "D": [TrendConcentration("D1 top 20, 200-day filter monthly", 20),
              TrendConcentration("D2 top 15, 200-day filter monthly", 15),
              TrendConcentration("D3 top 20, 200-day exit daily", 20, daily_exit=True)],
    }


# ---------------------------------------------------------------- stats

def stats(nav: pd.Series) -> dict:
    r = nav.pct_change().dropna()
    yrs = (nav.index[-1] - nav.index[0]).days / 365.25
    down = np.sqrt((np.minimum(r, 0) ** 2).mean()) * np.sqrt(252)
    years = nav.groupby(nav.index.year).last()
    prev = pd.Series([START_CASH] + list(years.values[:-1]), index=years.index)
    yr = years / prev - 1
    return {"cagr": (nav.iloc[-1] / START_CASH) ** (1 / yrs) - 1, "maxdd": (nav / nav.cummax() - 1).min(),
            "sortino": r.mean() * 252 / down if down > 0 else np.nan, "years": yr}


def spy_nav(D, lo, hi):
    s = D["spy"].loc[lo:hi]
    return START_CASH * s / s.iloc[0]


def run_window(D, w: str, only: set | None = None) -> list[dict]:
    lo, hi = WINDOWS[w]
    rows = []
    for arch, vs in variants().items():
        for v in vs:
            if only and v.name not in only:
                continue
            nav, pnl = Sim(D).run(v, lo, hi)
            top1 = pnl.index[0] if len(pnl) else None
            nav1, _ = Sim(D, exclude={top1}).run(v, lo, hi) if top1 else (nav, None)
            s, s1 = stats(nav), stats(nav1)
            rows.append({"arch": arch, "variant": v.name, "window": w, "cagr": s["cagr"], "maxdd": s["maxdd"],
                         "sortino": s["sortino"], "cagr_wo_top1": s1["cagr"], "top1": top1,
                         "top5": ", ".join(pnl.index[:5]), **{str(y): r for y, r in s["years"].items()}})
            nav.to_frame("nav").to_csv(ARCH / f"nav_{v.name.split()[0]}_{w}.csv")
            print(w, v.name, f"{s['cagr']:+.1%} dd {s['maxdd']:.1%} sortino {s['sortino']:.2f} | without {top1}: "
                  f"{s1['cagr']:+.1%}", flush=True)
    s = stats(spy_nav(D, lo, hi))
    rows.append({"arch": "SPY", "variant": "SPY", "window": w, "cagr": s["cagr"], "maxdd": s["maxdd"],
                 "sortino": s["sortino"], "cagr_wo_top1": np.nan, "top1": "", "top5": "",
                 **{str(y): r for y, r in s["years"].items()}})
    return rows


def audit(D, dates) -> list[str]:
    """Leak test: every signal is recomputed from a copy of the data cut off before the decision date (filings
    with datekey >= d and every price, volume and market cap from the fill day on removed). Any difference
    from the full-data signal means the signal saw the future."""
    L = []
    for d in dates:
        i = D["adj"].index.searchsorted(d)
        T = dict(D)
        for k in ("adj", "raw", "unadj", "dv30", "mcap"):
            x = D[k].copy()
            x.iloc[i:] = np.nan
            T[k] = x
        T["sf"] = D["sf"][D["sf"]["datekey"] < d]
        T["actions"] = D["actions"][D["actions"]["date"] < d]
        for name, fn in (("large-cap signals", large_signals), ("biotech list", biotech_signals),
                         ("value watchlist", watchlist_values)):
            a, c = fn(D, d), fn(T, d)
            same = a.index.equals(c.index) and np.allclose(a.select_dtypes("number").to_numpy(dtype=float),
                                                           c.select_dtypes("number").to_numpy(dtype=float),
                                                           equal_nan=True)
            L.append(f"| {d:%Y-%m-%d} | {name} | {len(a)} | {'identical' if same else 'DIFFERENT'} |")
            print(L[-1], flush=True)
    return L


def tables() -> str:
    """Side-by-side tables from the saved results (results/arch/*.csv)."""
    chosen = set(json.loads((ARCH / "chosen_on_train.json").read_text()).values())
    R = pd.concat([pd.read_csv(ARCH / f"{w}.csv") for w in ("train", "test")])
    spy = R[R["arch"] == "SPY"].set_index("window")["cagr"]
    pct = lambda x: "" if pd.isna(x) else f"{x:+.1%}"
    L = ["| Variant | Chosen on 2017-20 | 2017-20 CAGR | vs SPY | Max DD | Sortino | Without top stock | "
         "2021-25 CAGR (sealed) | vs SPY | Max DD | Sortino | Without top stock | Beat SPY both ways in 2021-25? |",
         "|" + "---|" * 13]
    for v in R["variant"].unique():
        a = R[(R["variant"] == v) & (R["window"] == "train")].iloc[0]
        c = R[(R["variant"] == v) & (R["window"] == "test")].iloc[0]
        wo = lambda r: "" if r["arch"] == "SPY" else f"{pct(r['cagr_wo_top1'])} (no {r['top1']})"
        beat = "" if v == "SPY" else ("yes" if c["cagr"] > spy["test"] and c["cagr_wo_top1"] > spy["test"] else "no")
        L.append(f"| {v} | {'**yes**' if v in chosen else ''} | {pct(a['cagr'])} | {pct(a['cagr'] - spy['train'])} | "
                 f"{pct(a['maxdd'])} | {a['sortino']:.2f} | {wo(a)} | {pct(c['cagr'])} | {pct(c['cagr'] - spy['test'])} | "
                 f"{pct(c['maxdd'])} | {c['sortino']:.2f} | {wo(c)} | {beat} |")
    yrs = [c for c in R.columns if c.isdigit()]
    L += ["", "| Variant | " + " | ".join(yrs) + " |", "|" + "---|" * (len(yrs) + 1)]
    for v in R["variant"].unique():
        if v not in chosen and v != "SPY":
            continue
        x = R[R["variant"] == v]
        cells = []
        for y in yrs:
            vals = x[y].dropna()
            cells.append(pct(vals.iloc[0]) if len(vals) else "")
        L.append(f"| {v} | " + " | ".join(cells) + " |")
    hc = [ARCH / f"{w}_house_costs.csv" for w in ("train", "test")]
    if all(p.exists() for p in hc):
        H = pd.concat([pd.read_csv(p) for p in hc])
        L += ["", "| Chosen variant, megacaps at the fund's 0.5% a side | 2017-20 CAGR | 2021-25 CAGR | 2021-25 vs SPY |",
              "|---|---|---|---|"]
        for v in H[H["arch"] != "SPY"]["variant"].unique():
            a = H[(H["variant"] == v) & (H["window"] == "train")]["cagr"].iloc[0]
            c = H[(H["variant"] == v) & (H["window"] == "test")]["cagr"].iloc[0]
            L.append(f"| {v} | {pct(a)} | {pct(c)} | {pct(c - spy['test'])} |")
    return "\n".join(L) + "\n"


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", choices=["train", "test", "audit"], required=True)
    args = ap.parse_args()
    if args.window == "audit":
        D = load()
        dates = [pd.Timestamp(x) for x in ("2018-07-01", "2020-04-01", "2022-10-01", "2025-05-01")]
        L = ["| Decision date | Signal | Names | Full data vs data cut off before the date |", "|---|---|---|---|"]
        (ARCH / "leak_audit_table.md").write_text("\n".join(L + audit(D, dates)) + "\n")
        return
    ARCH.mkdir(parents=True, exist_ok=True)
    chosen_path = ARCH / "chosen_on_train.json"
    if args.window == "test" and not chosen_path.exists():
        raise SystemExit("choose variants on train first")
    D = load()
    rows = run_window(D, args.window)
    R = pd.DataFrame(rows)
    R.to_csv(ARCH / f"{args.window}.csv", index=False)
    if args.window == "train":
        best = R[R["arch"] != "SPY"].sort_values("cagr", ascending=False).groupby("arch").head(1)
        chosen_path.write_text(json.dumps(dict(zip(best["arch"], best["variant"])), indent=2) + "\n")
    else:
        # cost check on the chosen variants: megacaps at the fund's own 0.5% a side instead of 0.10%
        global TIERS
        TIERS = TIERS[1:]
        chosen = set(json.loads(chosen_path.read_text()).values())
        for w in ("train", "test"):
            S = pd.DataFrame(run_window(D, w, only=chosen))
            S.to_csv(ARCH / f"{w}_house_costs.csv", index=False)
        (ARCH / "tables.md").write_text(tables())


if __name__ == "__main__":
    main()
