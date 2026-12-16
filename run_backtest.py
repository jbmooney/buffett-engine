"""Out-of-sample test of the Phase 1 screener, free of survivorship bias.

Rebuilds the S&P 500 as it stood on a past date (including companies since acquired,
renamed or bankrupt), runs the screener using only filings available by then, and
measures what the top picks returned afterwards versus SPY.

Usage:  python run_backtest.py [--as-of 2017-03-31] [--top 25]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import fetch, metrics, normalize, valuation as val
from run_phase1 import CHECK_NAMES, score, quality  # noqa: F401  (shared ranking rules)

HERE = Path(__file__).parent
OUT = HERE / "results"
COMPONENTS = HERE / "data" / "sp500_historical_components.csv"   # github.com/fja05680/sp500
LEGACY = HERE / "data" / "legacy_ticker_ciks.json"               # tickers no longer listed with the SEC
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def sec_tickers() -> dict[str, int]:
    path = fetch.DATA_DIR / "company_tickers.json"
    if not path.exists():
        r = fetch._get(TICKERS_URL, fetch._sec_limiter, {"User-Agent": fetch.SEC_USER_AGENT})
        path.write_bytes(r.content)
    data = json.loads(path.read_text())
    return {v["ticker"].replace("-", "."): int(v["cik_str"]) for v in data.values()}


def members_on(date: str) -> list[str]:
    h = pd.read_csv(COMPONENTS, parse_dates=["date"])
    return h[h.date <= date].iloc[-1].tickers.split(",")


def is_financial(sic: int | None) -> bool:
    # Banks, credit, brokers, insurers (SIC 6000-6411). REITs (6798) stay in the main group.
    return sic is not None and 6000 <= sic <= 6411


def sic_code(cik: int) -> int | None:
    path = fetch.DATA_DIR / "submissions" / f"{cik}.json"
    if not path.exists():
        r = fetch._get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", fetch._sec_limiter,
                       {"User-Agent": fetch.SEC_USER_AGENT})
        if r is None:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sic": r.json().get("sic")}))
    sic = json.loads(path.read_text()).get("sic")
    return int(sic) if sic else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2017-03-31", help="screen date; filings after it are ignored")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()
    as_of = pd.Timestamp(args.as_of)

    tick = sec_tickers()
    legacy = json.loads(LEGACY.read_text())
    cik_to_now = {}
    for t, c in tick.items():
        cik_to_now.setdefault(c, t)
    members = members_on(str(as_of.date()))
    rows, unmapped, thin, panels = [], [], [], {}
    for t in members:
        cik = tick.get(t) or legacy.get(t)
        if not cik:
            unmapped.append(t)
            continue
        facts = fetch.fetch_companyfacts(int(cik))
        if not facts:
            unmapped.append(t)
            continue
        panel, _ = normalize.annual_panel(facts, as_of=args.as_of)
        panel = panel.dropna(subset=["net_income"]) if len(panel) else panel
        if len(panel) < metrics.MIN_YEARS:
            thin.append(t)
            continue
        now = cik_to_now.get(int(cik))
        prices = fetch.fetch_prices(now) if now else None
        res, _ = metrics.evaluate_company(panel, prices)
        panels[int(cik)] = (panel, facts, prices)
        res.update({"ticker_then": t, "ticker_now": now, "cik": int(cik),
                    "group": "financials" if is_financial(sic_code(int(cik))) else "main"})
        rows.append(res)
    df = pd.DataFrame(rows).drop_duplicates("cik")  # share classes / old+new tickers of one company

    g = df[df.group == "main"].copy()
    mlist = metrics.CORE_METRICS
    sc = g.apply(lambda r: score(r, mlist), axis=1)
    g["passed"], g["evaluated"] = [s[0] for s in sc], [s[1] for s in sc]
    g["score"] = g["passed"] + 0.5 * (len(mlist) - g["evaluated"])
    g["quality"] = quality(g, {"roic_median": True, "roe_median": True, "gross_margin_median": True,
                               "debt_to_earnings_median": False, "sga_to_gross_profit_median": False,
                               "capex_to_net_income_median": False, "retained_earnings_test_ratio": True})
    g = g[g.evaluated >= 5].sort_values(["score", "evaluated", "quality"], ascending=False)
    g.insert(0, "rank", range(1, len(g) + 1))

    # Forward total returns (dividends included) from the screen date to the latest month.
    spy = val.price_frame(fetch.fetch_prices("SPY"))["adjclose"]
    start = spy.index[spy.index <= as_of][-1]
    end = spy.index[-1]
    years = (end - start).days / 365.25

    def fwd(sym):
        if not isinstance(sym, str):
            return np.nan
        px = val.price_frame(fetch.fetch_prices(sym))
        if px.empty or px.index[0] > start:
            return np.nan
        a = px["adjclose"]
        return a[a.index <= end].iloc[-1] / a[a.index <= start].iloc[-1] - 1

    g["total_return"] = [fwd(s) for s in g.ticker_now]
    spy_ret = spy[end] / spy[start] - 1

    # Screen + price: of the top 50 quality names, keep those >=25% below owner-earnings value then.
    tsy = val.treasury_yield(fetch.fetch_prices("^TNX"))
    rate = max(val.HURDLE, float(tsy[tsy.index <= as_of].iloc[-1]))
    discounts = {}
    for _, r in g.head(50).iterrows():
        panel, facts, prices = panels[r.cik]
        iv = val.value_at(panel, rate)["intrinsic_value"]
        px = val.price_frame(prices)
        shares = val.share_history(facts, panel, val.split_events(prices))
        mcap = val.monthly_market_cap(px, shares)
        mc = mcap[mcap.index <= as_of].dropna() if not mcap.empty else mcap
        discounts[r.cik] = 1 - mc.iloc[-1] / iv if len(mc) and iv > 0 else np.nan
    g["discount_then"] = g.cik.map(discounts)
    cheap = g.head(50)[g.head(50).discount_then >= 0.25]
    top = g.head(args.top)
    rest = g.iloc[args.top:]

    def cagr(r):
        return (1 + r) ** (1 / years) - 1

    OUT.mkdir(exist_ok=True)
    g.to_csv(OUT / f"backtest_{as_of:%Y%m%d}_ranked.csv", index=False)
    priced = top.total_return.notna()
    L = [f"# Out-of-sample screener test: S&P 500 as of {as_of:%Y-%m-%d}", "",
         f"Universe: the {len(members)} index members on that date, including companies since acquired or renamed. "
         f"Only filings made by {as_of:%Y-%m-%d} were used (the decade window is {int(top.first_fy.min())}–{int(top.last_fy.max())}, "
         "since XBRL starts around 2009). "
         f"Unmapped to SEC data: {len(unmapped)} ({', '.join(unmapped) or 'none'}). Too little XBRL history: {len(thin)}.", "",
         f"Holding period {start:%Y-%m} to {end:%Y-%m} ({years:.1f} years), total return with dividends, equal-weighted.", "",
         "| Portfolio | Names with prices | Total return | Per year |", "|---|---|---|---|",
         f"| Top {args.top} by screener | {priced.sum()} of {len(top)} | {top.total_return.mean():+.0%} | {cagr(top.total_return.mean()):+.1%} |",
         f"| Rest of main group | {rest.total_return.notna().sum()} of {len(rest)} | {rest.total_return.mean():+.0%} | {cagr(rest.total_return.mean()):+.1%} |",
         f"| Top 50 that were ≥25% below value | {cheap.total_return.notna().sum()} of {len(cheap)} | "
         f"{cheap.total_return.mean():+.0%} | {cagr(cheap.total_return.mean()) if len(cheap) else float('nan'):+.1%} |",
         f"| SPY | | {spy_ret:+.0%} | {cagr(spy_ret):+.1%} |", "",
         f"Cheap names then: {', '.join(cheap.ticker_then) or 'none'}.", "",
         f"Names without a price today were acquired or delisted; their returns are missing, not zero.", "",
         f"## The top {args.top} as screened then", "", "| # | Then | Now | Passed | Total return since |", "|---|---|---|---|---|"]
    for _, r in top.iterrows():
        ret = "n/a (delisted/acquired)" if pd.isna(r.total_return) else f"{r.total_return:+.0%}"
        L.append(f"| {r['rank']} | {r.ticker_then} | {r.ticker_now if isinstance(r.ticker_now, str) else ''} | {r.passed}/{r.evaluated} | {ret} |")
    (OUT / f"backtest_{as_of:%Y%m%d}_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
