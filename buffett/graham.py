"""Deterministic layer for the Partnership engine: every number the reader sees is computed here.

Graham & Dodd / early-Buffett-partnership arithmetic from SEC XBRL frames, never from prose:
haircut net current asset value, diluted share count, cash burn against the margin of safety,
near-term debt against cash, dilution and buybacks. The LLM layer only reads text.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from run_smallcap import first_of, frame

# Haircuts on current assets (Security Analysis, ch. on liquidating value; Graham's own rough figures).
HAIRCUTS = {"cash": 1.0, "st_investments": 1.0, "receivables": 0.8, "inventory": 0.5, "other_current": 0.0}
GENERAL_GATE = 0.66       # price <= 2/3 of haircut NCAV per share
NEAR_GATE = 1.0           # worth a read for hidden assets
INSTANT_LAG = 45


def _quarters(today: pd.Timestamp, back: int = 6):
    for q in pd.period_range(end=pd.Period(today, "Q"), periods=back + 1, freq="Q")[::-1]:
        if q.end_time + pd.Timedelta(days=INSTANT_LAG) <= today:
            yield q


def instant(tags: list[str], today: pd.Timestamp, unit="USD", tax="us-gaap", skip: int = 0) -> pd.Series:
    """Latest filed quarter-end value (optionally `skip` quarters further back), first tag that has it."""
    qs = list(_quarters(today, 12))[skip:skip + 4]
    out = pd.Series(dtype=float)
    for q in qs:
        out = out.combine_first(first_of(*[frame(tax, t, unit, f"CY{q.year}Q{q.quarter}I") for t in tags]))
    return out


def annual(tags: list[str], today: pd.Timestamp, unit="USD") -> pd.Series:
    out = pd.Series(dtype=float)
    for y in (today.year - 1, today.year - 2):
        fs = []
        for t in tags:
            f = frame("us-gaap", t, unit, f"CY{y}")
            fs.append(f[f["end"] + pd.Timedelta(days=90) <= today])
        out = out.combine_first(first_of(*fs))
    return out


OCF_TAGS = ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]


def ttm_ocf(cik: int, today: pd.Timestamp) -> float | None:
    """Trailing-twelve-month operating cash flow from filings public by `today`: the last fiscal year
    plus the latest year-to-date 10-Q figure minus the same period a year earlier. Cash flow statements
    are year-to-date in 10-Qs, so the annual frame alone can be up to 15 months stale (backlog 33)."""
    from .fetch import fetch_companyfacts
    facts = fetch_companyfacts(cik)
    if not facts:
        return None
    rows = []
    for tag in OCF_TAGS:
        rows += facts.get("facts", {}).get("us-gaap", {}).get(tag, {}).get("units", {}).get("USD", [])
    if not rows:
        return None
    f = pd.DataFrame(rows)
    if "start" not in f:
        return None
    f["start"], f["end"], f["filed"] = (pd.to_datetime(f[c], errors="coerce") for c in ("start", "end", "filed"))
    f = f[(f["filed"] <= today) & f["start"].notna()].copy()
    f["days"] = (f["end"] - f["start"]).dt.days
    f = f.sort_values("filed").drop_duplicates(["start", "end"], keep="last")
    years = f[f["days"].between(350, 380)]
    if years.empty:
        return None
    fy = years.sort_values("end").iloc[-1]
    ytd = f[(f["end"] > fy["end"]) & (f["start"] > fy["end"] - pd.Timedelta(days=10))
            & f["days"].between(80, 300)].sort_values("end")
    if ytd.empty:
        return float(fy["val"])
    y = ytd.iloc[-1]
    prior = f[(abs((f["end"] - (y["end"] - pd.DateOffset(years=1))).dt.days) <= 10)
              & (abs(f["days"] - y["days"]) <= 10)]
    if prior.empty:
        return float(fy["val"])
    return float(fy["val"] + y["val"] - prior.iloc[-1]["val"])


def balance_sheet(today: pd.Timestamp) -> pd.DataFrame:
    d = pd.DataFrame({
        "current_assets": instant(["AssetsCurrent"], today),
        # Unrestricted cash only: restricted cash is usually pledged and can't reach shareholders.
        "cash": instant(["CashAndCashEquivalentsAtCarryingValue"], today),
        "cash_incl_restricted": instant(["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"], today),
        "restricted_cash": instant(["RestrictedCashAndCashEquivalents", "RestrictedCash",
                                    "RestrictedCashAndCashEquivalentsAtCarryingValue"], today),
        "minority_interest": instant(["MinorityInterest"], today),
        "st_investments": instant(["ShortTermInvestments", "MarketableSecuritiesCurrent",
                                   "AvailableForSaleSecuritiesDebtSecuritiesCurrent"], today),
        "receivables": instant(["AccountsReceivableNetCurrent"], today),
        "inventory": instant(["InventoryNet"], today),
        "liabilities": instant(["Liabilities"], today),
        "liab_and_equity": instant(["LiabilitiesAndStockholdersEquity"], today),
        "equity_total": instant(["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
                                 "StockholdersEquity"], today),
        "equity": instant(["StockholdersEquity"], today),
        "preferred": instant(["PreferredStockValue"], today),
        "debt_current": instant(["DebtCurrent", "LongTermDebtCurrent"], today),
        "shares_out": instant(["EntityCommonStockSharesOutstanding"], today, "shares", "dei"),
        "shares_out_2y": instant(["EntityCommonStockSharesOutstanding"], today, "shares", "dei", skip=8),
        "ocf": annual(["NetCashProvidedByUsedInOperatingActivities"], today),
        "net_income": annual(["NetIncomeLoss", "ProfitLoss"], today),
        "revenue": annual(["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"], today),
        "buybacks": annual(["PaymentsForRepurchaseOfCommonStock"], today),
        "issuance": annual(["ProceedsFromIssuanceOfCommonStock"], today),
        "dividends": annual(["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"], today),
    })
    diluted = pd.Series(dtype=float)
    for q in list(_quarters(today, 6))[:4]:
        diluted = diluted.combine_first(frame("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding",
                                              "shares", f"CY{q.year}Q{q.quarter}")["val"].astype(float))
    d["shares_weighted_diluted"] = diluted.reindex(d.index)
    # Unfunded pensions and lease liabilities are already inside total liabilities under current US GAAP.
    d["liabilities"] = d["liabilities"].combine_first(d["liab_and_equity"] - d["equity_total"])
    fallback = (d["cash_incl_restricted"] - d["restricted_cash"].fillna(0)).clip(lower=0)
    d["cash_restricted_unknown"] = d["cash"].isna() & d["cash_incl_restricted"].notna() & d["restricted_cash"].isna()
    d["cash"] = d["cash"].combine_first(fallback)
    # Minority holders own part of the subsidiaries' assets; equity_total minus parent equity is their share.
    d["minority_interest"] = d["minority_interest"].combine_first(
        (d["equity_total"] - d["equity"]).where(lambda x: x > 0))
    return d


def graham_numbers(d: pd.DataFrame) -> pd.DataFrame:
    """Add haircut NCAV, the Generals gate and the code-side kill flags. `d` needs price and shares."""
    d = d.copy()
    # Diluted share count: the larger of shares outstanding and weighted diluted shares, but filers
    # sometimes tag counts in thousands, so a figure far from the cover-page count is ignored.
    base = d["shares_out"].combine_first(d.get("shares_universe", d["shares_out"]))
    wd = d["shares_weighted_diluted"].where((d["shares_weighted_diluted"] / base).between(0.5, 3))
    d["shares_diluted"] = pd.concat([base, wd], axis=1).max(axis=1)
    z = lambda c: d[c].fillna(0.0)
    known = z("cash") + z("st_investments") + z("receivables") + z("inventory")
    d["other_current"] = (d["current_assets"] - known).clip(lower=0)
    d["adj_current_assets"] = sum(HAIRCUTS[k] * z(k) for k in HAIRCUTS)
    d["adj_ncav"] = d["adj_current_assets"] - d["liabilities"] - z("preferred") - z("minority_interest")
    d["adj_ncav_ps"] = d["adj_ncav"] / d["shares_diluted"]
    d["mcap_diluted"] = d["price"] * d["shares_diluted"]
    d["price_to_adj_ncav"] = np.where(d["adj_ncav"] > 0, d["mcap_diluted"] / d["adj_ncav"], np.nan)
    classified = d["current_assets"].notna()  # NCAV means nothing for unclassified balance sheets (REITs, banks)
    d["general"] = classified & (d["price_to_adj_ncav"] <= GENERAL_GATE)
    d["near_general"] = classified & (d["price_to_adj_ncav"] <= NEAR_GATE)
    burn = (-d["ocf"]).clip(lower=0)
    d["months_burn_to_price"] = np.where(burn > 0, (d["adj_ncav"] - d["mcap_diluted"]) / (burn / 12), np.inf)
    d["dilution_2y"] = d["shares_out"] / d["shares_out_2y"] - 1
    flags = pd.DataFrame({
        "burn_erodes_margin_24m": d["months_burn_to_price"] < 24,
        "debt_due_exceeds_cash": z("debt_current") > z("cash") + z("st_investments"),
        "serial_dilution": (d["dilution_2y"] > 0.20) | (z("issuance") > 0.10 * d["mcap_diluted"]),
        "no_revenue": ~(d["revenue"] > 0),
    })
    d["code_flags"] = flags.apply(lambda r: [k for k, v in r.items() if v], axis=1)
    d["returns_capital"] = (z("buybacks") > 0) | (z("dividends") > 0)
    return d


def facts_text(r: pd.Series) -> str:
    """The figures block the reader sees: computed in code, labelled, with units."""
    m = lambda v: "n/a" if pd.isna(v) else f"${v / 1e6:,.1f}M"
    ps = lambda v: "n/a" if pd.isna(v) or not np.isfinite(v) else f"${v:,.2f}"
    return "\n".join([
        f"Price: {ps(r.get('price'))}   Diluted shares: {r.get('shares_diluted', np.nan):,.0f}   "
        f"Market cap (diluted): {m(r.get('mcap_diluted'))}",
        f"Cash {m(r.get('cash'))} @100% | Short-term investments {m(r.get('st_investments'))} @100% | "
        f"Receivables {m(r.get('receivables'))} @80% | Inventory {m(r.get('inventory'))} @50% | "
        f"Other current {m(r.get('other_current'))} @0%",
        f"Total liabilities {m(r.get('liabilities'))} | Preferred {m(r.get('preferred'))} | "
        f"Minority interest {m(r.get('minority_interest'))}"
        + (" | Cash figure may include restricted cash" if r.get("cash_restricted_unknown") else ""),
        f"Haircut NCAV {m(r.get('adj_ncav'))} = {ps(r.get('adj_ncav_ps'))}/share | "
        f"Price / haircut NCAV = {r.get('price_to_adj_ncav', np.nan):.2f}",
        f"Operating cash flow (trailing 12 months, from the latest 10-Q where filed) {m(r.get('ocf'))} | Net income {m(r.get('net_income'))} | "
        f"Revenue {m(r.get('revenue'))}",
        f"Debt due within a year {m(r.get('debt_current'))} | Buybacks {m(r.get('buybacks'))} | "
        f"Dividends {m(r.get('dividends'))} | Stock issued {m(r.get('issuance'))}",
        f"Share count change over 2 years: {r.get('dilution_2y', np.nan):+.1%}",
        f"Code flags: {', '.join(r.get('code_flags') or []) or 'none'}",
    ])
