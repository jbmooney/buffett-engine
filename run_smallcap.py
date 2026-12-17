"""Small-cap Buffett screens, backtested across every SEC filer (not just the S&P 500).

Buffett said he could earn far more on a small sum by fishing among tiny, ignored
companies. This tests two versions of that idea, rebalanced every 30 June:

  net-net  : Graham/early-Buffett "cigar butts" -- market cap below net current
             asset value (current assets minus ALL liabilities), operating companies only.
  quality  : small (US$50M-2B) companies with ROE >= 15% in each of the last 3 years,
             liabilities <= equity, and a P/E of 15 or less.

Fundamentals come from SEC XBRL "frames" (one file per tag per period, covering every
filer, including companies that later died), so the screen itself is survivorship-free.
Only figures for periods that ended at least 90 days before the formation date are used.

Prices come from Yahoo, which only knows tickers that still exist. Companies we cannot
price are counted, and their effect is bounded: once assuming they returned 0%, once
assuming they went to zero. See results/smallcap_report.md.

Usage:  python run_smallcap.py
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import fetch
from buffett.valuation import price_frame, split_events

FRAMES_URL = "https://data.sec.gov/api/xbrl/frames/{tax}/{tag}/{unit}/{period}.json"
FIRST_YEAR, LAST_YEAR = 2011, 2026          # formation years (30 June)
LAG_DAYS = 90                               # figures must be this old at formation
RESULTS = Path(__file__).parent / "results"
BENCHMARKS = {"SPY": "S&P 500", "IWM": "Russell 2000 (small caps)", "IWC": "Micro-cap index"}


def frame(tax: str, tag: str, unit: str, period: str) -> pd.DataFrame:
    path = fetch.DATA_DIR / "frames" / f"{tax}_{tag}_{unit}_{period}.json"
    if path.exists():
        data = json.loads(path.read_text())
    else:
        r = fetch._get(FRAMES_URL.format(tax=tax, tag=tag, unit=unit, period=period), fetch._sec_limiter,
                       {"User-Agent": fetch.SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"})
        data = r.json().get("data", []) if r is not None else []
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    df = pd.DataFrame(data)
    if df.empty:
        empty = pd.DataFrame(columns=["cik", "val", "end", "name", "loc"])
        empty["end"] = pd.to_datetime(empty["end"])
        return empty.set_index("cik")
    df["end"] = pd.to_datetime(df["end"])
    return df.rename(columns={"entityName": "name"}).drop_duplicates("cik").set_index("cik")


def first_of(*frames_: pd.DataFrame) -> pd.Series:
    out = pd.Series(dtype=float)
    for f in frames_:
        out = out.combine_first(f["val"].astype(float))
    return out


def fundamentals(year: int) -> pd.DataFrame:
    """Everything known about every filer on 30 June `year`."""
    form = pd.Timestamp(f"{year}-06-30")
    cutoff = form - pd.Timedelta(days=LAG_DAYS)

    def inst(tag, y, q="Q4I", tax="us-gaap", unit="USD"):
        f = frame(tax, tag, unit, f"CY{y}{q}")
        return f[f["end"] <= cutoff]

    def annual(tag, y):
        f = frame("us-gaap", tag, "USD", f"CY{y}")
        return f[f["end"] <= cutoff]

    y = year - 1
    ca = inst("AssetsCurrent", y)
    df = pd.DataFrame({"current_assets": ca["val"].astype(float), "name": ca["name"], "loc": ca["loc"]})
    liab = first_of(inst("Liabilities", y))
    # Filers without a total-liabilities line: total L&E minus equity (incl. minority interest).
    le = first_of(inst("LiabilitiesAndStockholdersEquity", y))
    eq_all = first_of(inst("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", y),
                      inst("StockholdersEquity", y))
    df["liabilities"] = liab.combine_first(le - eq_all)
    df["equity"] = first_of(inst("StockholdersEquity", y))
    df["shares"] = first_of(inst("EntityCommonStockSharesOutstanding", year, "Q1I", "dei", "shares"),
                            inst("CommonStockSharesOutstanding", y, "Q4I", "us-gaap", "shares"))
    df["public_float"] = first_of(frame("dei", "EntityPublicFloat", "USD", f"CY{y}Q2I"))
    df["ncav"] = df["current_assets"] - df["liabilities"]

    # Latest fiscal year already reported, then the two before it.
    def ni_rev(yy):
        ni = first_of(annual("NetIncomeLoss", yy), annual("ProfitLoss", yy))
        rev = first_of(annual("Revenues", yy), annual("RevenueFromContractWithCustomerExcludingAssessedTax", yy),
                       annual("SalesRevenueNet", yy))
        return ni, rev

    ni0, rev0 = ni_rev(y)
    ni0b, rev0b = ni_rev(y - 1)
    latest_is_prev = ni0.reindex(df.index).isna()  # fiscal year not yet reported -> step back a year
    df["net_income"] = ni0.reindex(df.index).combine_first(ni0b.reindex(df.index))
    df["revenue"] = rev0.reindex(df.index).combine_first(rev0b.reindex(df.index))
    roes = []
    for k in range(3):
        a = ni_rev(y - k)[0].reindex(df.index)
        b = ni_rev(y - 1 - k)[0].reindex(df.index)
        ni_k = a.where(~latest_is_prev, b)
        eq_k = first_of(frame("us-gaap", "StockholdersEquity", "USD", f"CY{y - k}Q4I")).reindex(df.index)
        eq_kb = first_of(frame("us-gaap", "StockholdersEquity", "USD", f"CY{y - 1 - k}Q4I")).reindex(df.index)
        roes.append(ni_k / eq_k.where(~latest_is_prev, eq_kb))
    df["roe_min3"] = pd.concat(roes, axis=1).where(lambda r: r.notna().all(axis=1)).min(axis=1)
    df["year"] = year
    return df


def ticker_map() -> dict[int, str]:
    path = fetch.DATA_DIR / "company_tickers.json"
    if not path.exists():
        r = fetch._get("https://www.sec.gov/files/company_tickers.json", fetch._sec_limiter,
                       {"User-Agent": fetch.SEC_USER_AGENT})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    data = json.loads(path.read_text())
    out: dict[int, str] = {}
    for row in data.values():  # first listed ticker = primary share class
        out.setdefault(int(row["cik_str"]), row["ticker"])
    return out


_px_cache: dict[str, tuple[pd.DataFrame, list]] = {}


def prices(sym: str):
    if sym not in _px_cache:
        raw = fetch.fetch_prices(sym, start="2010-01-01")
        _px_cache[sym] = (price_frame(raw), split_events(raw))
    return _px_cache[sym]


def as_traded(px: pd.DataFrame, splits, when: pd.Timestamp) -> float | None:
    """Price as it actually traded at `when` (Yahoo back-adjusts for later splits)."""
    m = when.to_period("M").to_timestamp()
    if m not in px.index or (px.index[0] > m):
        return None
    factor = np.prod([r for d, r in splits if d > when + pd.offsets.MonthEnd(0)] or [1.0])
    return float(px.at[m, "close"] * factor)


def one_year_return(px: pd.DataFrame, year: int) -> float | None:
    start = pd.Timestamp(f"{year}-06-01")
    if start not in px.index:
        return None
    later = px.loc[start:pd.Timestamp(f"{year + 1}-06-01"), "adjclose"]
    return float(later.iloc[-1] / later.iloc[0] - 1)  # delisted mid-year: last price, then cash


def candidates(f: pd.DataFrame) -> pd.DataFrame:
    """Loose pre-filter using last year's public float, so we only price plausible names."""
    op = f[(f["revenue"] > 0)]
    nn = op[(op["ncav"] > 0) & (op["public_float"].isna() | (op["public_float"] < 2 * op["ncav"]))]
    q = op[(op["roe_min3"] >= 0.15) & (op["liabilities"] <= op["equity"]) & (op["net_income"] > 0)
           & (op["public_float"].isna() | op["public_float"].between(10e6, 6e9))]
    return f.loc[sorted(set(nn.index) | set(q.index))]


def screen(year: int, tickers: dict[int, str]) -> pd.DataFrame:
    f = candidates(fundamentals(year))
    f = f[f["shares"] > 0].copy()
    f["ticker"] = [tickers.get(c) for c in f.index]
    syms = [s for s in f["ticker"].dropna().unique() if s not in _px_cache]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(prices, syms))
    form = pd.Timestamp(f"{year}-06-30")
    rows = []
    for cik, r in f.iterrows():
        px, sp = prices(r["ticker"]) if isinstance(r["ticker"], str) else (pd.DataFrame(), [])
        price = as_traded(px, sp, form) if not px.empty else None
        mcap = price * r["shares"] if price else np.nan
        ret = one_year_return(px, year) if price else None
        rows.append({"cik": cik, "ticker": r["ticker"], "name": r["name"], "loc": r["loc"], "year": year,
                     "price": price, "mcap": mcap, "ncav": r["ncav"], "public_float": r["public_float"],
                     "equity": r["equity"], "liabilities": r["liabilities"], "net_income": r["net_income"],
                     "roe_min3": r["roe_min3"], "ret": ret, "priced": price is not None})
    d = pd.DataFrame(rows)
    tradeable = (d["price"] >= 0.5) & (d["mcap"] >= 5e6)
    d["netnet"] = tradeable & (d["mcap"] < d["ncav"])
    d["netnet_deep"] = tradeable & (d["mcap"] < 2 / 3 * d["ncav"])
    d["netnet_profit"] = d["netnet"] & (d["net_income"] > 0)  # closer to Buffett's own cigar butts
    d["quality"] = (d["mcap"].between(50e6, 2e9) & (d["roe_min3"] >= 0.15)
                    & (d["liabilities"] <= d["equity"]) & (d["net_income"] > 0)
                    & (d["mcap"] <= 15 * d["net_income"]))
    # Unpriceable companies that would probably have passed, judged on last year's public float.
    up = ~d["priced"]
    d["netnet_unpriced"] = up & (d["public_float"] >= 5e6) & (d["public_float"] < d["ncav"])
    d["quality_unpriced"] = (up & d["public_float"].between(25e6, 1.5e9) & (d["roe_min3"] >= 0.15)
                             & (d["liabilities"] <= d["equity"]) & (d["net_income"] > 0)
                             & (d["public_float"] <= 12 * d["net_income"]))
    return d


def bench_returns() -> pd.DataFrame:
    out = {}
    for sym in BENCHMARKS:
        px, _ = prices(sym)
        out[sym] = {y: one_year_return(px, y) for y in range(FIRST_YEAR, LAST_YEAR + 1)}
    return pd.DataFrame(out)


def summarise(all_: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for y, d in all_.groupby("year"):
        row = {"year": y}
        for col in ["netnet", "netnet_deep", "netnet_profit", "quality"]:
            p = d[d[col]]
            r = p["ret"].dropna()
            row[f"{col}_n"] = len(r)
            row[f"{col}_mean"] = r.mean() if len(r) else np.nan
            row[f"{col}_median"] = r.median() if len(r) else np.nan
            row[f"{col}_lost"] = (r < -0.9).mean() if len(r) else np.nan
            rows_us = p[p["loc"].astype(str).str.startswith("US")]["ret"].dropna()
            row[f"{col}_us_mean"] = rows_us.mean() if len(rows_us) else np.nan
        for col in ["netnet", "quality"]:
            miss = int(d[f"{col}_unpriced"].sum())
            n = row[f"{col}_n"]
            row[f"{col}_missing"] = miss
            m = row[f"{col}_mean"]
            row[f"{col}_worst"] = (m * n - miss) / (n + miss) if n + miss else np.nan
            row[f"{col}_flat"] = (m * n) / (n + miss) if n + miss else np.nan
        row.update({b: bench.at[y, b] for b in BENCHMARKS})
        rows.append(row)
    return pd.DataFrame(rows).set_index("year")


def cagr(s: pd.Series) -> float:
    s = s.dropna()
    return float((1 + s).prod() ** (1 / len(s)) - 1) if len(s) else np.nan


def write_report(t: pd.DataFrame, all_: pd.DataFrame) -> str:
    full = t[t.index < LAST_YEAR]  # last formation year has under 12 months of returns
    pct = lambda v: "n/a" if pd.isna(v) else f"{v * 100:+.1f}%"
    lines = ["# Small-cap Buffett screens: backtest across every SEC filer", "",
             f"Formed each 30 June {FIRST_YEAR}-{LAST_YEAR - 1}, held 12 months, equal weight, "
             "dividends included. Fundamentals from SEC XBRL frames (every filer, including companies "
             "that later died), using only figures at least 90 days old. Prices from Yahoo.", "",
             "## Compound annual return", "",
             "| Strategy | Priced picks only | Missing picks at 0% | Missing picks at -100% (extreme) |", "|---|---|---|---|"]
    for col, label in [("netnet", "Net-nets (market cap < NCAV)"), ("quality", "Small quality (ROE >=15% x3, P/E <=15)")]:
        lines.append(f"| {label} | {pct(cagr(full[f'{col}_mean']))} | {pct(cagr(full[f'{col}_flat']))} "
                     f"| {pct(cagr(full[f'{col}_worst']))} |")
    lines.append(f"| Deep net-nets (< 2/3 NCAV) | {pct(cagr(full['netnet_deep_mean']))} | | |")
    lines.append(f"| Profitable net-nets (net income > 0) | {pct(cagr(full['netnet_profit_mean']))} | | |")
    lines.append(f"| Net-nets, US-based only | {pct(cagr(full['netnet_us_mean']))} | | |")
    lines.append(f"| Small quality, US-based only | {pct(cagr(full['quality_us_mean']))} | | |")
    for b, label in BENCHMARKS.items():
        lines.append(f"| {label} ({b}) | {pct(cagr(full[b]))} | | |")
    recent = full[full.index >= 2022]  # years where few would-be picks are missing
    lines += ["", f"Recent years only ({recent.index.min()}-{recent.index.max()}), where few picks are missing: "
              f"net-nets {pct(cagr(recent['netnet_mean']))}, small quality {pct(cagr(recent['quality_mean']))}, "
              + ", ".join(f"{b} {pct(cagr(recent[b]))}" for b in BENCHMARKS) + "."]
    lines += ["", "## Year by year (12 months from 30 June)", "",
              "| Year | Net-nets (n) | median | lost >90% | missing | Quality (n) | missing | SPY | IWM | IWC |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for y, r in t.iterrows():
        lines.append(f"| {y}{'*' if y == LAST_YEAR else ''} | {pct(r['netnet_mean'])} ({r['netnet_n']}) | "
                     f"{pct(r['netnet_median'])} | {pct(r['netnet_lost'])} | {r['netnet_missing']} | "
                     f"{pct(r['quality_mean'])} ({r['quality_n']}) | {r['quality_missing']} | "
                     f"{pct(r['SPY'])} | {pct(r['IWM'])} | {pct(r['IWC'])} |")
    lines += ["", f"\\* {LAST_YEAR}: June to today only, not in the compound figures.", "",
              "## Caveats", "",
              "- **Missing companies.** Yahoo only prices tickers that still exist, so companies that later "
              "delisted or were bought out cannot be priced. 'missing' counts the ones that would probably "
              "have passed (judged on last year's public float). The two right-hand columns bound their effect.",
              "- **Trading costs are not included.** Many net-nets trade only a few thousand dollars a day; "
              "real buy/sell spreads of 2-5% a year would come off these returns.",
              "- **Yahoo microcap prices** sometimes contain bad ticks; medians are shown alongside means.",
              "- Banks and insurers do not report current assets, so they never qualify as net-nets.", ""]
    return "\n".join(lines)


def main() -> None:
    tickers = ticker_map()
    frames_ = []
    for y in range(FIRST_YEAR, LAST_YEAR + 1):
        d = screen(y, tickers)
        print(y, "candidates", len(d), "priced", int(d["priced"].sum()), "netnets", int(d["netnet"].sum()),
              "quality", int(d["quality"].sum()), flush=True)
        frames_.append(d)
    all_ = pd.concat(frames_)
    t = summarise(all_, bench_returns())
    RESULTS.mkdir(exist_ok=True)
    all_[all_["netnet"] | all_["quality"] | all_["netnet_unpriced"] | all_["quality_unpriced"]].to_csv(
        RESULTS / "smallcap_picks.csv", index=False)
    t.to_csv(RESULTS / "smallcap_by_year.csv")
    report = write_report(t, all_)
    (RESULTS / "smallcap_report.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
