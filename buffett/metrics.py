"""The seven Buffett screening metrics, computed per year and judged over the window.

A metric PASSES when both hold over the (up to) 10-year window:
  * the median meets the threshold, and
  * at least 80% of the years with data meet it (8 of 10).
Years where a ratio is not meaningful (e.g. ROE with negative equity) are left
out of that metric and flagged, rather than counted as failures.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW = 10
MIN_YEARS = 6          # fewer usable years -> metric is "n/a" for that company
CONSISTENCY = 0.8      # share of years that must pass (8 of 10)
DEFAULT_TAX = 0.21
ROIC_CAP = 1.0         # negative or tiny invested capital -> cap ROIC at 100%

THRESHOLDS = {
    # metric: (direction, pass threshold, ideal threshold or None)
    "roic": (">", 0.15, None),
    "roe": (">", 0.15, None),
    "debt_to_earnings": ("<", 3.0, None),
    "gross_margin": (">", 0.40, None),
    "sga_to_gross_profit": ("<", 0.30, None),
    "capex_to_net_income": ("<", 0.50, 0.25),
}
CORE_METRICS = list(THRESHOLDS) + ["retained_earnings_test"]


def _avg_with_prior(s: pd.Series) -> pd.Series:
    prior = s.shift(1)
    return ((s + prior) / 2).fillna(s)


def yearly_ratios(p: pd.DataFrame) -> pd.DataFrame:
    """Per-year metric values; NaN means not computable / not meaningful."""
    out = pd.DataFrame(index=p.index)
    pretax, tax = p["pretax_income"], p["income_tax"]
    rate = (tax / pretax).where(pretax > 0).clip(0, 0.35).fillna(DEFAULT_TAX)
    ebit = p["operating_income"].fillna(pretax + p["interest_expense"].fillna(0))
    nopat = ebit * (1 - rate)
    ic = _avg_with_prior(p["equity"] + p["total_debt"] - p["cash"].fillna(0))
    roic = nopat / ic
    roic = roic.where(ic > 0, np.where(nopat > 0, ROIC_CAP, np.nan))
    out["roic"] = roic.clip(upper=ROIC_CAP)
    out["roic_ic_nonpositive"] = (ic <= 0) & (nopat > 0)

    avg_eq = _avg_with_prior(p["equity"])
    out["roe"] = (p["net_income"] / avg_eq).where(avg_eq > 0)
    out["roe_equity_negative"] = avg_eq <= 0

    ni = p["net_income"]
    # Loss years make the ratio meaningless; record +inf so the year fails.
    out["debt_to_earnings"] = (p["lt_debt_noncurrent"] / ni).where(ni > 0, np.inf)
    out.loc[p["lt_debt_noncurrent"].isna(), "debt_to_earnings"] = np.nan

    rev = p["revenue"]
    out["gross_margin"] = (p["gross_profit"] / rev).where(rev > 0)
    gp = p["gross_profit"]
    out["sga_to_gross_profit"] = (p["sga"] / gp).where(gp > 0)
    out["capex_to_net_income"] = (p["capex"] / ni).where(ni > 0, np.inf)
    out.loc[p["capex"].isna(), "capex_to_net_income"] = np.nan
    return out


def judge(values: pd.Series, direction: str, threshold: float) -> dict:
    v = values.dropna()
    n = len(v)
    if n < MIN_YEARS:
        return {"median": np.nan, "years": n, "years_pass": np.nan, "pass": np.nan}
    ok = v > threshold if direction == ">" else v < threshold
    med = float(np.median(v))
    med_ok = med > threshold if direction == ">" else med < threshold
    passed = bool(med_ok and ok.sum() >= np.ceil(CONSISTENCY * n))
    return {"median": med, "years": n, "years_pass": int(ok.sum()), "pass": passed}


def as_traded_price(prices: dict | None, date: pd.Timestamp) -> float:
    """Month-end close on/just before `date`, un-adjusted for later splits."""
    if not prices:
        return np.nan
    try:
        res = prices["chart"]["result"][0]
        ts = pd.to_datetime(res["timestamp"], unit="s")
        close = pd.Series(res["indicators"]["quote"][0]["close"], index=ts).dropna()
    except (KeyError, IndexError, TypeError):
        return np.nan
    # Monthly bars are stamped at the start of the month; use the bar that contains `date`.
    eligible = close[close.index <= date]
    if eligible.empty:
        return np.nan
    px = float(eligible.iloc[-1])
    splits = (res.get("events") or {}).get("splits") or {}
    for sp in splits.values():
        if pd.to_datetime(sp["date"], unit="s") > date:
            px *= sp["numerator"] / sp["denominator"]
    return px


def retained_earnings_test(p: pd.DataFrame, prices: dict | None) -> dict:
    """Buffett's $1 test: market value added >= earnings retained over the window.

    Retained = net income - dividends - buybacks + stock issued, so capital returned
    through buybacks isn't counted as 'kept'. Market cap uses the as-traded
    price at each fiscal year end times the cover-page share count.
    """
    first, last = p.index[0], p.index[-1]
    shares = p["dei_shares"] if "dei_shares" in p else pd.Series(np.nan, index=p.index)
    shares = shares.fillna(p["shares_outstanding"]).fillna(p["diluted_shares"])
    # Multi-class companies (e.g. Visa) report share counts only by class; fall back to
    # net income / diluted EPS, kept only if it implies a sane P/E against the price.
    implied = (p["net_income"] / p["eps_diluted"]).where(p["eps_diluted"] > 0)
    shares = shares.fillna(implied)
    mcap = {}
    for fy in (first, last):
        px = as_traded_price(prices, p.at[fy, "period_end"])
        mc = px * shares.get(fy, np.nan)
        ni = p.at[fy, "net_income"]
        if ni > 0 and not 2 <= mc / ni <= 300:  # share count/price mismatch (e.g. BRK class A vs B)
            mc = np.nan
        mcap[fy] = mc
    later = p.loc[p.index > first]
    retained = (later["net_income"] - later["dividends"].fillna(0) - later["buybacks"].fillna(0)
                + later["stock_issued"].fillna(0)).sum(min_count=1)
    d_mcap = mcap[last] - mcap[first]
    if np.isnan(d_mcap) or np.isnan(retained) or last - first < MIN_YEARS - 1:
        return {"pass": np.nan, "market_cap_start": mcap[first], "market_cap_end": mcap[last],
                "sum_retained": retained, "ratio": np.nan}
    if retained <= 0:
        passed, ratio = d_mcap >= 0, np.nan
    else:
        ratio = d_mcap / retained
        passed = ratio >= 1
    return {"pass": bool(passed), "market_cap_start": mcap[first], "market_cap_end": mcap[last],
            "sum_retained": retained, "ratio": ratio}


def evaluate_company(panel: pd.DataFrame, prices: dict | None) -> tuple[dict, pd.DataFrame]:
    p = panel.dropna(subset=["net_income"]).tail(WINDOW)
    yr = yearly_ratios(p)
    res: dict = {"first_fy": int(p.index[0]), "last_fy": int(p.index[-1]), "n_years": len(p)}
    for m, (direction, thr, ideal) in THRESHOLDS.items():
        j = judge(yr[m], direction, thr)
        for k, v in j.items():
            res[f"{m}_{k}"] = v
        if ideal is not None:
            ji = judge(yr[m], direction, ideal)
            res[f"{m}_ideal"] = ji["pass"]
    gm = yr["gross_margin"].dropna()
    if len(gm) >= 6 and res.get("gross_margin_pass") is True:
        # "stable or rising": the latest 3-year average can't sit >5 points below the first 3.
        trend = gm.tail(3).mean() - gm.head(3).mean()
        res["gross_margin_trend"] = trend
        res["gross_margin_pass"] = bool(trend >= -0.05)
    re = retained_earnings_test(p, prices)
    for k, v in re.items():
        res[f"retained_earnings_test_{k}" if k != "pass" else "retained_earnings_test_pass"] = v
    res["flag_roic_negative_ic_years"] = int(yr["roic_ic_nonpositive"].sum())
    res["flag_roe_negative_equity_years"] = int(yr["roe_equity_negative"].sum())
    g = p["goodwill"].dropna()
    res["flag_goodwill_growth"] = float(g.iloc[-1] / g.iloc[0] - 1) if len(g) > 1 and g.iloc[0] > 0 else np.nan
    sbc_ratio = (p["sbc"] / p["net_income"]).where(p["net_income"] > 0)
    res["flag_sbc_to_net_income_median"] = float(sbc_ratio.median()) if sbc_ratio.notna().any() else np.nan
    for f in ("flag_gp_assumed_revenue", "flag_capex_implied", "flag_debt_assumed_zero"):
        res[f] = int(p[f].sum())
    yr = yr.join(p[["revenue", "net_income", "period_end"]])
    return res, yr
