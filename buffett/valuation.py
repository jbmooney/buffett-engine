"""Phase 2: Owner Earnings intrinsic value and the buying-window backtest.

Owner earnings (Buffett, 1986 letter) = net income + D&A - maintenance CapEx.
10-Ks don't split maintenance from growth CapEx, so maintenance CapEx is
approximated by depreciation, capped at total CapEx (a company can't spend less
on upkeep than it spends in total).

Valuation: average owner earnings of the last 3 years, grown for 10 years at the
company's historical growth (clipped to 0-10%), then a 2.5% terminal growth rate,
discounted at the higher of 10% (Buffett's hurdle) and the 10-year Treasury yield.
Net cash is added and debt subtracted to get equity value.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HURDLE = 0.10
TERMINAL_GROWTH = 0.025
GROWTH_CAP = 0.10
YEARS = 10
BASE_YEARS = 3
FILING_LAG_DAYS = 90    # a fiscal year's numbers are usable ~3 months after year end


def owner_earnings(p: pd.DataFrame) -> pd.Series:
    da = p["depreciation"]
    capex = p["capex"]
    maintenance = np.minimum(capex, da).fillna(capex)
    return p["net_income"] + da.fillna(0) - maintenance


def _cagr(a: float, b: float, years: int) -> float:
    if years <= 0 or not (a > 0 and b > 0):
        return np.nan
    return (b / a) ** (1 / years) - 1


def growth_estimate(p: pd.DataFrame, oe: pd.Series) -> float:
    """Conservative growth: the lower of revenue and owner-earnings CAGR, clipped to 0-10%."""
    span = min(len(p) - BASE_YEARS, 7)
    if span < 3:
        return np.nan
    rev = p["revenue"]
    g_rev = _cagr(rev.iloc[-span - 1], rev.iloc[-1], span) if rev.notna().all() else np.nan
    oe_old = oe.iloc[-span - BASE_YEARS:-span].mean()
    oe_new = oe.iloc[-BASE_YEARS:].mean()
    g_oe = _cagr(oe_old, oe_new, span)
    g = np.nanmin([g_rev, g_oe]) if not (np.isnan(g_rev) and np.isnan(g_oe)) else np.nan
    return float(np.clip(g, 0.0, GROWTH_CAP)) if not np.isnan(g) else np.nan


def dcf(base: float, growth: float, rate: float, terminal: float = TERMINAL_GROWTH) -> float:
    if not base > 0 or np.isnan(growth):
        return np.nan
    t = np.arange(1, YEARS + 1)
    flows = base * (1 + growth) ** t
    pv = (flows / (1 + rate) ** t).sum()
    tv = flows[-1] * (1 + terminal) / (rate - terminal)
    return float(pv + tv / (1 + rate) ** YEARS)


def value_at(p: pd.DataFrame, rate: float, normalized: bool = False) -> dict:
    """Intrinsic equity value using only the rows in `p` (call with history up to a date).

    normalized=True values the company on mid-cycle earnings: its median owner-earnings
    margin over the window times the latest 3-year average revenue, so a cyclical at
    peak margins isn't valued as if the peak lasts."""
    p = p.tail(YEARS)
    oe = owner_earnings(p)
    base = oe.tail(BASE_YEARS).mean()
    if normalized:
        margin = (oe / p["revenue"]).dropna()
        if len(margin) >= 5:
            base = min(base, float(margin.median()) * p["revenue"].tail(BASE_YEARS).mean())
    g = growth_estimate(p, oe)
    ev = dcf(base, g, rate)
    last = p.iloc[-1]
    net_cash = (last["cash"] if pd.notna(last["cash"]) else 0) - (last["total_debt"] if pd.notna(last["total_debt"]) else 0)
    equity = ev + net_cash if not np.isnan(ev) else np.nan
    return {"owner_earnings_base": base, "growth": g, "discount_rate": rate,
            "net_cash": net_cash, "intrinsic_value": equity}


# ---- prices, shares and market caps on a split-adjusted basis -------------

def price_frame(prices: dict | None) -> pd.DataFrame:
    """Monthly split-adjusted close and dividend-adjusted close (for returns)."""
    if not prices:
        return pd.DataFrame()
    try:
        res = prices["chart"]["result"][0]
        idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
        df = pd.DataFrame({"close": res["indicators"]["quote"][0]["close"],
                           "adjclose": res["indicators"]["adjclose"][0]["adjclose"]}, index=idx)
    except (KeyError, IndexError, TypeError):
        return pd.DataFrame()
    df = df.dropna()
    df.index = df.index.to_period("M").to_timestamp()  # month start
    return df[~df.index.duplicated(keep="last")]


def split_events(prices: dict | None) -> list[tuple[pd.Timestamp, float]]:
    try:
        sp = prices["chart"]["result"][0].get("events", {}).get("splits", {}) or {}
    except (KeyError, IndexError, TypeError):
        return []
    return [(pd.to_datetime(s["date"], unit="s"), s["numerator"] / s["denominator"]) for s in sp.values()]


def share_history(facts: dict, panel: pd.DataFrame, splits) -> pd.Series:
    """Share counts on today's split-adjusted basis, dated when they became known."""
    rows = []
    dei = facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {})
    for f in dei.get("units", {}).get("shares", []):
        if f.get("form") in ("10-K", "10-Q") and f.get("val"):
            rows.append((pd.Timestamp(f["end"]), float(f["val"])))
    if not rows:  # multi-class filers: net income / diluted EPS, known after filing
        implied = (panel["net_income"] / panel["eps_diluted"]).where(panel["eps_diluted"] > 0).dropna()
        rows = [(panel.at[fy, "period_end"] + pd.Timedelta(days=FILING_LAG_DAYS), v) for fy, v in implied.items()]
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series(dict(rows)).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    factor = pd.Series([np.prod([r for d, r in splits if d > t]) for t in s.index], index=s.index)
    return s * factor


def monthly_market_cap(px: pd.DataFrame, shares: pd.Series) -> pd.Series:
    if px.empty or shares.empty:
        return pd.Series(dtype=float)
    sh = shares.reindex(shares.index.union(px.index)).ffill().reindex(px.index)
    return px["close"] * sh


# ---- backtest --------------------------------------------------------------

def treasury_yield(tnx: dict | None) -> pd.Series:
    df = price_frame(tnx)
    return (df["close"] / 100) if not df.empty else pd.Series(dtype=float)


def valuation_history(panel: pd.DataFrame, tsy: pd.Series, min_years: int = 6) -> pd.DataFrame:
    """Intrinsic value computed each fiscal year with only the data known then."""
    rows = []
    for i in range(min_years, len(panel) + 1):
        hist = panel.iloc[:i]
        known = hist["period_end"].iloc[-1] + pd.Timedelta(days=FILING_LAG_DAYS)
        y = tsy[tsy.index <= known]
        rate = max(HURDLE, float(y.iloc[-1]) if len(y) else 0)
        v = value_at(hist, rate)
        v.update({"fy": hist.index[-1], "known_from": known})
        rows.append(v)
    return pd.DataFrame(rows)


def backtest(panel: pd.DataFrame, px: pd.DataFrame, mcap: pd.Series, tsy: pd.Series,
             mos_levels=(0.25, 0.5)) -> tuple[pd.DataFrame, pd.DataFrame]:
    vh = valuation_history(panel, tsy)
    if vh.empty or mcap.empty:
        return vh, pd.DataFrame()
    iv = vh.set_index("known_from")["intrinsic_value"].sort_index()
    m = pd.DataFrame({"market_cap": mcap, "adjclose": px["adjclose"]}).dropna()
    m["intrinsic_value"] = iv.reindex(iv.index.union(m.index)).ffill().reindex(m.index)
    m = m.dropna(subset=["intrinsic_value"])
    m["discount"] = 1 - m["market_cap"] / m["intrinsic_value"]
    for k in (12, 36):
        m[f"fwd_{k}m"] = m["adjclose"].shift(-k) / m["adjclose"] - 1
    for mos in mos_levels:
        m[f"buy_{int(mos * 100)}"] = m["discount"] >= mos
    return vh, m


def windows(m: pd.DataFrame, col: str) -> list[str]:
    """Contiguous runs of buy months, e.g. '2020-03..2020-05'."""
    if m.empty or not m[col].any():
        return []
    out, start, prev = [], None, None
    for t, flag in m[col].items():
        if flag and start is None:
            start = t
        if not flag and start is not None:
            out.append((start, prev))
            start = None
        prev = t
    if start is not None:
        out.append((start, prev))
    return [f"{a:%Y-%m}" + ("" if a == b else f"..{b:%Y-%m}") for a, b in out]
