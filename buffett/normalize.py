"""Turn raw XBRL companyfacts into a uniform annual panel.

Each line item has an ordered list of candidate us-gaap tags. For every fiscal
year we take the first tag (in priority order) that reports a value, so a company
that switches tags mid-decade (e.g. Revenues -> RevenueFromContractWith...) still
gets a continuous series. When several filings report the same period, the
latest-filed value wins (this picks up restatements and split adjustments).
"""
from __future__ import annotations

import pandas as pd

# Flow items (income statement / cash flow): need a ~1-year duration.
FLOW_TAGS: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueGoodsNet",
        "RevenuesNetOfInterestExpense",
    ],
    "cogs": [
        "CostOfGoodsAndServicesSold",
        "CostOfRevenue",
        "CostOfGoodsSold",
        "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization",
        "CostOfServices",
        "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization",
    ],
    "gross_profit": ["GrossProfit"],
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "g_and_a": ["GeneralAndAdministrativeExpense"],
    "selling_marketing": ["SellingAndMarketingExpense", "MarketingAndAdvertisingExpense",
                          "MarketingExpense", "SellingExpense", "AdvertisingExpense"],
    "operating_income": ["OperatingIncomeLoss"],
    "pretax_income": [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic",
    ],
    "income_tax": ["IncomeTaxExpenseBenefit"],
    "interest_expense": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "net_income": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PaymentsForCapitalImprovements",
        "PaymentsToAcquireOtherPropertyPlantAndEquipment",
    ],
    "depreciation": [
        "DepreciationDepletionAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
        "DepreciationAndAmortization",
        "Depreciation",
    ],
    "dividends": [
        "PaymentsOfDividends",
        "PaymentsOfDividendsCommonStock",
        "DividendsCommonStockCash",
        "DividendsCommonStock",
        "Dividends",
    ],
    "buybacks": ["PaymentsForRepurchaseOfCommonStock", "PaymentsForRepurchaseOfEquity"],
    "stock_issued": ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "diluted_shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "eps_diluted": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
}

# Balance-sheet items: point-in-time at fiscal year end.
INSTANT_TAGS: dict[str, list[str]] = {
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "lt_debt_noncurrent": [
        "LongTermDebtNoncurrent",
        "LongTermDebtAndCapitalLeaseObligations",
        "LongTermDebtAndFinanceLeaseObligationsNoncurrent" ,
        "LongTermNotesPayable",
        "SeniorLongTermNotes",
        "OtherLongTermDebtNoncurrent",
        "UnsecuredLongTermDebt",
        "LongTermDebt",  # last resort: includes the current portion
    ],
    "debt_current": [
        "DebtCurrent",
        "LongTermDebtCurrent",
        "LongTermDebtAndCapitalLeaseObligationsCurrent",
        "ShortTermBorrowings",
        "CommercialPaper",
    ],
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "Cash",
    ],
    "goodwill": ["Goodwill"],
    "shares_outstanding": ["CommonStockSharesOutstanding"],
    "net_ppe": ["PropertyPlantAndEquipmentNet",
                "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"],
}

# Service businesses that genuinely have no "cost of sales" line: treat gross profit
# as revenue when the company never reports COGS or gross profit.
NO_COGS_SUBINDUSTRIES = {
    "Transaction & Payment Processing Services", "Financial Exchanges & Data",
    "Insurance Brokers", "Application Software", "Research & Consulting Services",
}

DEI_SHARES = "EntityCommonStockSharesOutstanding"
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "20-F", "40-F"}


def _annual_series(units: dict, flow: bool, unit_pref=("USD", "shares", "USD/shares"), as_of: str | None = None) -> pd.Series:
    unit = next((u for u in unit_pref if u in units), None)
    if unit is None:
        return pd.Series(dtype=float)
    rows = []
    for f in units[unit]:
        if f.get("form") not in ANNUAL_FORMS:
            continue
        if as_of and f.get("filed", "") > as_of:
            continue  # point-in-time: only what had been filed by then
        end = f.get("end")
        if flow:
            if "start" not in f:
                continue
            days = (pd.Timestamp(end) - pd.Timestamp(f["start"])).days
            if not 350 <= days <= 380:
                continue
        elif "start" in f:
            continue
        rows.append((end, f.get("filed", ""), f["val"]))
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows, columns=["end", "filed", "val"]).sort_values(["end", "filed"])
    s = df.groupby("end")["val"].last()
    s.index = pd.to_datetime(s.index)
    return s.astype(float)


def _merge_tags(gaap: dict, tags: list[str], flow: bool, as_of: str | None = None) -> tuple[pd.Series, set[str]]:
    merged = pd.Series(dtype=float)
    used: set[str] = set()
    for tag in tags:
        if tag not in gaap:
            continue
        s = _annual_series(gaap[tag]["units"], flow, as_of=as_of)
        if s.empty:
            continue
        new = s.index.difference(merged.index)
        if len(new):
            used.add(tag)
            merged = pd.concat([merged, s.loc[new]]).sort_index()
    return merged, used


def fiscal_year(end: pd.Timestamp) -> int:
    # Retailers close in late January/early February: label by the year most months fall in.
    return end.year - 1 if end.month <= 2 else end.year


def annual_panel(facts: dict, sub_industry: str = "", as_of: str | None = None) -> tuple[pd.DataFrame, dict]:
    """as_of (YYYY-MM-DD) keeps only facts filed by that date, for point-in-time backtests."""
    """Return (panel indexed by fiscal year, tag-usage map)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    series, usage = {}, {}
    for name, tags in FLOW_TAGS.items():
        series[name], usage[name] = _merge_tags(gaap, tags, flow=True, as_of=as_of)
    for name, tags in INSTANT_TAGS.items():
        series[name], usage[name] = _merge_tags(gaap, tags, flow=False, as_of=as_of)
    dei = facts.get("facts", {}).get("dei", {})
    if DEI_SHARES in dei:
        series["dei_shares"] = _annual_series(dei[DEI_SHARES]["units"], flow=False, as_of=as_of)

    # Fiscal-year ends are defined by annual net income (fallback: revenue).
    anchor = series["net_income"] if not series["net_income"].empty else series["revenue"]
    if anchor.empty:
        return pd.DataFrame(), usage
    ends = anchor.index
    panel = pd.DataFrame(index=ends)
    for name, s in series.items():
        if name == "dei_shares":
            continue
        # Balance-sheet dates can drift a day or two from the income-statement end.
        panel[name] = s.reindex(ends, method="nearest", tolerance=pd.Timedelta(days=7)) if len(s) else float("nan")

    # dei shares are cover-page counts dated a few weeks after year end.
    if "dei_shares" in series and len(series["dei_shares"]):
        ds = series["dei_shares"]
        vals = []
        for e in ends:
            after = ds[(ds.index > e) & (ds.index <= e + pd.Timedelta(days=150))]
            vals.append(after.iloc[0] if len(after) else float("nan"))
        panel["dei_shares"] = vals

    panel["period_end"] = panel.index
    panel["fy"] = [fiscal_year(e) for e in panel.index]
    panel = panel.drop_duplicates("fy", keep="last").set_index("fy").sort_index()

    # Derived line items.
    gp = panel["gross_profit"]
    derived_gp = panel["revenue"] - panel["cogs"]
    panel["gross_profit"] = gp.fillna(derived_gp)
    sga_parts = panel[["g_and_a", "selling_marketing"]]
    sga_sum = sga_parts.sum(axis=1, min_count=1).where(panel["g_and_a"].notna())
    panel["sga"] = panel["sga"].fillna(sga_sum)
    panel["flag_gp_assumed_revenue"] = False
    if (sub_industry in NO_COGS_SUBINDUSTRIES and panel["cogs"].isna().all()
            and panel["gross_profit"].isna().all()):
        panel["gross_profit"] = panel["revenue"]
        panel["flag_gp_assumed_revenue"] = True

    # CapEx fallback when the company used a custom tag: change in net PP&E + depreciation.
    implied_capex = (panel["net_ppe"].diff() + panel["depreciation"]).clip(lower=0)
    panel["flag_capex_implied"] = panel["capex"].isna() & implied_capex.notna()
    panel["capex"] = panel["capex"].fillna(implied_capex)

    # Debt-free companies often just omit debt tags. Assume zero debt in a missing
    # year only when interest expense is absent or tiny (<0.5% of revenue).
    low_interest = panel["interest_expense"].isna() | (panel["interest_expense"] < 0.005 * panel["revenue"])
    missing = panel["lt_debt_noncurrent"].isna() & low_interest
    panel["flag_debt_assumed_zero"] = missing
    panel.loc[missing, "lt_debt_noncurrent"] = 0.0
    panel["total_debt"] = panel["lt_debt_noncurrent"].fillna(0) + panel["debt_current"].fillna(0)
    panel.loc[panel["lt_debt_noncurrent"].isna() & panel["debt_current"].isna(), "total_debt"] = float("nan")
    return panel, usage
