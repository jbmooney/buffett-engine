"""Shadow sleeves: rules that did well on paper in the backtests, tracked forward with no money.

A shadow sleeve is never part of the fund. Each month it writes a cohort of picks (add-only, committed to git
before the fill date, like the fund's picks); every cohort is bought equally at the first close after the
formation date, held a fixed time, and scored after trading costs against its benchmark over the same days.
At a quarterly review a sleeve can be promoted only on its own forward record (paper/fund/IMPROVEMENT.md).

Sleeves (each backed by a free, survivorship-free backtest on Sharadar 2017-2025):
  lazy_10k      10-Ks that barely changed from last year's (top fifth by Jaccard word overlap), inside the
                top half by trap score; $100M-$10B, >= $250k a day; 6 months; benchmark IWM.
                results/redline_stage1.md: sealed 2022-25 +10.5%/yr vs base +3.8%, IWM +6.2%.
  cash_biotech  drug developers priced below net cash (cash + short-term investments - all liabilities)
                with >= 2 years of runway, skipping any that did a reverse split in the last two years
                (serial reverse-splitters, and their share counts are unreliable in free data); >= $250k a day; 12 months; benchmark XBI.
                results/cash_biotech.md: sealed 2021-25 +28.4% avg vs XBI +5.9% (lottery: median -10.6%).
  cash_biotech_small  the same rule down to $50k a day, positions sized $2-5k (the small-capacity idea).
  momentum_large  the 30 US companies over $10B with the best 12-1 month return; 12 months; benchmark SPY.
                results/quality_momentum.md: 2017-25 +19.7% vs SPY +15.5%, but carried by a few names.
  buyback_tender  companies that filed their own tender offer for common shares (first original SC TO-I in a
                year; cover title common/ordinary/class A/units, not notes, warrants, options, preferred) in the 3
                months before formation; $100M-$10B, >= $250k a day, price >= $2; 12 months; benchmark IWM.
                results/self_tender.md: sealed 2021-24 +17.5%/yr vs IWM +0.9%, but only ~30 names and the
                sealed years were seen twice. Forward record only, from January 2027 (backlog 48).
  otc_netnet    "less picked-over ponds" (backlog 37): SEC-reporting US companies whose stock trades over the
                counter (SEC company_tickers_exchange.json, exchange "OTC"), filing 10-Ks with US GAAP (a 10-K
                within 15 months), priced below net current asset value (current assets - all liabilities);
                no blank-check shells (SIC 6770), no business address outside the US (Chinese net-nets lost in
                run_smallcap.py), no reverse split in 2 years, no burn that eats half the NCAV within a year;
                price >= $0.10, market value >= $3M, >= $5k a day (positions would be $2-5k, the small-capacity
                idea); the 20 cheapest by price/NCAV; 12 months; benchmark IWC; costs 5% a side under $100k/day.
                UNTESTED: Sharadar has no OTC prices, so this is a forward record only, from January 2027.
                From February 2027 it also skips companies with a Form 25 or Form 15 in the past two years
                (going dark; found when MAPS, in the January cohort, said it will stop reporting).

Free data only: EDGAR (index, filings, companyfacts, submissions), Yahoo prices. The list of companies to
consider for cash_biotech and momentum_large comes from paper/shadows/universe.csv (Sharadar's ticker table,
December 2026: SIC code and size class), so listings after that date are missed until it is refreshed.

    python run_shadows.py --form [--date YYYY-MM-DD]   # write this month's cohorts (first trading days)
    python run_shadows.py                               # mark every cohort, write paper/shadows/report.md
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import events, fetch
from run_paper import daily

HERE = Path(__file__).parent
SH = HERE / "paper" / "shadows"
CFG = json.loads((HERE / "paper" / "fund" / "config.json").read_text())["liquidity"]
UNIVERSE = SH / "universe.csv"
BIO_SIC = {2834, 2835, 2836, 8731}
SLEEVES = {
    "lazy_10k": {"hold": 6, "bench": "IWM", "max": 15},
    "cash_biotech": {"hold": 12, "bench": "XBI", "max": 30},
    "cash_biotech_small": {"hold": 12, "bench": "XBI", "max": 30},
    "momentum_large": {"hold": 12, "bench": "SPY", "max": 30},
    # Company tenders for its own common shares (backlog 48, rule fixed 29-30 Dec 2026 from run_self_tender.py)
    "buyback_tender": {"hold": 12, "bench": "IWM", "max": 30, "start": "2027-01"},
    # Over-the-counter net-nets (backlog 37, rule fixed 31 Dec 2026), untestable backwards: forward record only
    "otc_netnet": {"hold": 12, "bench": "IWC", "max": 20, "start": "2027-01"},
    # 70% momentum top 30 (cap-weighted, bottom fifth by quality dropped), 20% biotechs below cash, 10% SPY
    "spy_barbell": {"hold": 12, "bench": "SPY", "max": 30, "start": "2027-01"},
    # Dormant panic sleeves (20-22 Dec 2026, run_panic.py / run_value_watchlist.py): a cohort forms only in a
    # month when SPY is down 10%+ over the last 3 months; otherwise the month is skipped.
    "panic_buyer": {"hold": 12, "bench": "SPY", "max": 40, "panic": True},
    "panic_buyer_jm": {"hold": 12, "bench": "SPY", "max": 40, "panic": True},
    "panic_value": {"hold": 12, "bench": "SPY", "max": 40, "panic": True},
}
PANIC_SPY_3M = -0.10
PANIC_DROP_3M = -0.30
AIRLINE_SIC = {4512, 4522}
VALUE_EXCL_SECTORS = {"Financial Services", "Real Estate", "Technology"}


def side_cost(dv: float) -> float:
    if dv < CFG["min_dollar_volume"]:
        return 0.03 if dv >= 1e5 else 0.05
    return next(c for floor, c in CFG["cost_tiers"] if dv >= floor)


# ---------------------------------------------------------------- free data helpers

_px: dict[str, pd.DataFrame | None] = {}


def px(sym: str) -> pd.DataFrame | None:
    if sym not in _px:
        try:
            _px[sym] = daily(sym, "2025-01-01")
        except Exception:
            _px[sym] = None
    return _px[sym]


def tape(sym: str, d: pd.Timestamp) -> dict | None:
    """Last close before d, 30-day dollar volume, 12-1 month return."""
    p = px(sym)
    if p is None:
        return None
    p = p[p.index < d]
    if len(p) < 40 or p.index[-1] < d - pd.Timedelta(days=7):   # stale: delisted or halted
        return None
    dv = float((p["close"] * p["volume"].fillna(0)).tail(30).mean())
    a = p["adjclose"]
    mom = float(a.iloc[-22] / a.iloc[-253] - 1) if len(a) > 253 else np.nan
    r3 = float(a.iloc[-1] / a.iloc[-64] - 1) if len(a) >= 64 else np.nan
    return {"close": float(p["close"].iloc[-1]), "dv": dv, "momentum": mom, "ret3m": r3}


_facts: dict[int, dict] = {}


def splits(sym: str, d: pd.Timestamp) -> list[tuple[pd.Timestamp, float]]:
    """(date, new shares per old share) for every split before d, from Yahoo's events."""
    try:
        raw = fetch.fetch_prices(sym, start="2020-01-01", refresh=True) or {}
        ev = raw["chart"]["result"][0].get("events", {}).get("splits", {})
    except Exception:
        return []
    out = [(pd.Timestamp(v["date"], unit="s"), v["numerator"] / v["denominator"]) for v in ev.values()]
    return [(t, r) for t, r in out if t < d]


def shares_now(f: dict, sym: str, d: pd.Timestamp) -> tuple[float, bool]:
    """Reported shares carried forward through later splits (Yahoo prices are split-adjusted), and whether
    the company did a reverse split in the last two years (a red flag the rules skip)."""
    sp = splits(sym, d)
    end = pd.Timestamp(f["shares_end"]) if f.get("shares_end") else d
    factor = float(np.prod([r for t, r in sp if t > end] or [1.0]))
    reverse = any(r < 1 and t >= d - pd.Timedelta(days=730) for t, r in sp)
    return f["shares"] * factor, reverse


def facts_asof(cik: int, d: pd.Timestamp) -> dict:
    """Latest values filed before d from EDGAR companyfacts (point in time by filing date)."""
    if cik in _facts:
        return _facts[cik]
    cached = fetch.DATA_DIR / "companyfacts" / f"CIK{cik:010d}.json.gz"
    fresh = cached.exists() and pd.Timestamp.now() - pd.Timestamp(cached.stat().st_mtime, unit="s") < pd.Timedelta(days=2)
    data = fetch.fetch_companyfacts(cik, refresh=not fresh) or {}
    f = data.get("facts", {})

    def last(tax, tags, unit="USD", annual=False):
        for t in tags:
            rows = f.get(tax, {}).get(t, {}).get("units", {}).get(unit, [])
            rows = [r for r in rows if pd.Timestamp(r["filed"]) < d and (not annual or r.get("fp") == "FY")
                    and (not annual or "start" in r)]
            if rows:
                rows.sort(key=lambda r: (r["end"], r["filed"]))
                return float(rows[-1]["val"]), rows[-1]["end"]
        return np.nan, None

    def ago(tax, tags, unit, days):
        for t in tags:
            rows = f.get(tax, {}).get(t, {}).get("units", {}).get(unit, [])
            rows = [r for r in rows if pd.Timestamp(r["filed"]) < d
                    and pd.Timestamp(r["end"]) <= d - pd.Timedelta(days=days)]
            if rows:
                rows.sort(key=lambda r: r["end"])
                return float(rows[-1]["val"])
        return np.nan

    shares_tags = ["EntityCommonStockSharesOutstanding"]
    sh, sh_end = last("dei", shares_tags, "shares")
    out = {
        "shares": sh, "shares_end": sh_end,
        "shares_2y": ago("dei", shares_tags, "shares", 700),
        "cash": last("us-gaap", ["CashAndCashEquivalentsAtCarryingValue",
                                 "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"])[0],
        "sti": last("us-gaap", ["ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
                                "MarketableSecuritiesCurrent"])[0],
        "liabilities": last("us-gaap", ["Liabilities"])[0],
        "ocf": last("us-gaap", ["NetCashProvidedByUsedInOperatingActivities"], annual=True)[0],
        "buybacks": last("us-gaap", ["PaymentsForRepurchaseOfCommonStock"], annual=True)[0],
        "issuance": last("us-gaap", ["ProceedsFromIssuanceOfCommonStock"], annual=True)[0],
        "assets": last("us-gaap", ["Assets"])[0],
        "current_assets": last("us-gaap", ["AssetsCurrent"])[0],
        "last_10k": max([pd.Timestamp(r["filed"]) for r in f.get("us-gaap", {}).get("Assets", {}).get("units", {})
                         .get("USD", []) if r.get("form") == "10-K" and pd.Timestamp(r["filed"]) < d] or [None],
                        key=lambda x: x or pd.Timestamp(0)),
        "gross_profit": last("us-gaap", ["GrossProfit"], annual=True)[0],
        "net_income": last("us-gaap", ["NetIncomeLoss"], annual=True)[0],
        "debt": np.nansum([last("us-gaap", ["LongTermDebt", "LongTermDebtNoncurrent"])[0],
                           last("us-gaap", ["ShortTermBorrowings", "DebtCurrent"])[0]]),
    }
    if np.isnan(out["shares"]):
        out["shares"], out["shares_end"] = last("us-gaap", ["CommonStockSharesOutstanding"], "shares")
    _facts[cik] = out
    return out


def universe() -> pd.DataFrame:
    """Companies to consider, kept only where EDGAR's current ticker list still gives the same ticker for the
    CIK (a ticker reused by a new company after a takeover would otherwise be priced as the old one)."""
    u = pd.read_csv(UNIVERSE)
    tm = tickers()
    return u[[tm.get(int(c)) == t for c, t in zip(u["cik"], u["ticker"])]]


def tickers() -> dict[int, str]:
    from run_smallcap import ticker_map
    return ticker_map()


# ---------------------------------------------------------------- formation

def form_lazy(d: pd.Timestamp) -> list[dict]:
    import run_redline as rl
    from buffett.filings import ARCHIVE_URL  # noqa: F401  (keeps the import path checked)
    idx = events.recent_index(d - pd.Timedelta(days=1), days=45)
    tk = idx[(idx["form"] == "10-K")].drop_duplicates("cik", keep="last")
    tmap = tickers()
    uni = universe().set_index("cik")
    rows = []
    for r in tk.itertuples():
        sym = tmap.get(r.cik)
        if not sym:
            continue
        sec = uni["sector"].get(r.cik) if r.cik in uni.index else None
        if isinstance(sec, str) and sec in ("Financial Services", "Real Estate"):
            continue
        rows.append({"cik": r.cik, "ticker": sym, "filed": r.filed, "path": r.path})
    C = pd.DataFrame(rows)
    if C.empty:
        return []
    with ThreadPoolExecutor(6) as ex:
        tp = list(ex.map(lambda s: tape(s, d), C["ticker"]))
    C["close"] = [t["close"] if t else np.nan for t in tp]
    C["dv"] = [t["dv"] if t else np.nan for t in tp]
    C = C[(C["close"] >= 2) & (C["dv"] >= CFG["min_dollar_volume"])]
    F = pd.DataFrame([facts_asof(c, d) for c in C["cik"]], index=C.index)
    C = C.join(F)
    C["shares"] = [shares_now(f, t, d)[0] for f, t in zip(F.to_dict("records"), C["ticker"])]
    C["mcap"] = C["close"] * C["shares"]
    C = C[C["mcap"].between(1e8, 1e10)]
    C["dilution_2y"] = C["shares"] / C["shares_2y"] - 1
    C["buyback_yield"] = (C["buybacks"].fillna(0) - C["issuance"].fillna(0)) / C["mcap"]
    burn = (-C["ocf"]).clip(lower=0)
    netcash = C["cash"].fillna(0) + C["sti"].fillna(0) - C["liabilities"].fillna(0)
    C["flag"] = ((burn > 0) & (netcash / (burn / 12) < 24)) | (C["dilution_2y"] > 0.2)
    rk = lambda s: s.rank(pct=True)
    C["trap_score"] = rk(C["mcap"]) + rk(-C["dilution_2y"]).fillna(0.5) + rk(C["buyback_yield"]) - C["flag"]
    C = C[C["trap_score"] >= C["trap_score"].median()]
    # Previous 10-K of each company, filed 9-15 months before this one.
    past = pd.concat([events._index(q.year, q.quarter) for q in
                      pd.period_range(d - pd.Timedelta(days=480), d - pd.Timedelta(days=250), freq="Q")])
    past = past[past["form"] == "10-K"]
    jac = []
    for r in C.itertuples():
        p = past[(past["cik"] == r.cik) & (past["filed"] <= r.filed - pd.Timedelta(days=270))
                 & (past["filed"] >= r.filed - pd.Timedelta(days=460))]
        if p.empty:
            jac.append(np.nan)
            continue
        a = rl._vec(rl.html_text(rl.first_document(r.path)))
        b_ = rl._vec(rl.html_text(rl.first_document(p["path"].iloc[-1])))
        jac.append(rl._jac(a, b_) if sum(a.values()) >= 500 and sum(b_.values()) >= 500 else np.nan)
    C["jaccard"] = jac
    C = C.dropna(subset=["jaccard"])
    C = C[C["jaccard"] >= C["jaccard"].quantile(0.8)].nlargest(SLEEVES["lazy_10k"]["max"], "jaccard")
    return [{"ticker": r.ticker, "cik": int(r.cik), "why": f"10-K filed {r.filed:%Y-%m-%d}, word overlap with "
             f"last year's {r.jaccard:.3f}, trap score {r.trap_score:.2f}", "dv": r.dv} for r in C.itertuples()]


def form_biotech(d: pd.Timestamp, floor: float) -> list[dict]:
    u = universe()
    u = u[u["siccode"].isin(BIO_SIC)]
    rows = []
    for r in u.itertuples():
        t = tape(r.ticker, d)
        if not t or t["close"] < 1 or t["dv"] < floor:
            continue
        f = facts_asof(int(r.cik), d)
        shares, reverse = shares_now(f, r.ticker, d)
        if reverse:
            continue
        net = np.nan_to_num(f["cash"]) + np.nan_to_num(f["sti"]) - np.nan_to_num(f["liabilities"])
        mcap = t["close"] * shares
        if not (net > 0 and mcap > 0 and mcap < net):
            continue
        burn = max(-(f["ocf"] if np.isfinite(f["ocf"]) else 0.0), 0.0)
        runway = net / (burn / 12) if burn > 0 else np.inf
        if runway < 24:
            continue
        rows.append({"ticker": r.ticker, "cik": int(r.cik), "dv": t["dv"], "p_cash": mcap / net,
                     "why": f"price {mcap / net:.2f}x net cash, runway {min(runway, 999):.0f} months"})
    rows.sort(key=lambda x: x["p_cash"])
    return rows[:SLEEVES["cash_biotech"]["max"]]


def tender_title(cik: int, accession: str) -> str:
    """The words just before "(Title of Class of Securities)" on a Schedule TO cover, as run_self_tender.kinds."""
    from buffett import freshness
    raw = freshness.raw_filing(int(cik), accession) or ""
    t = re.sub(r"\s+", " ", re.sub(r"&#?\w+;", " ", re.sub(r"<[^>]+>", " ", raw[:400000])))
    i = t.lower().find("(title of class of securities)")
    return t[max(0, i - 250):i] if i > 0 else ""


def is_common_title(title: str) -> bool:
    tail = title[-140:]
    return (bool(re.search(r"common|ordinary|class a|units", tail, re.I))
            and not re.search(r"preferred|rights|warrant|option|note|debenture", tail, re.I))


def form_buyback_tender(d: pd.Timestamp) -> list[dict]:
    """Same event as run_self_tender.py: an original SC TO-I filed in the 3 months before d, the company's first
    in 365 days, for common shares. The backtest's universe panel (run_redline) is replaced by the same
    filters on live data: a current ticker, price >= $2, 30-day dollar volume >= the fund floor, $100M-$10B."""
    qs = pd.period_range(d - pd.Timedelta(days=470), d - pd.Timedelta(days=1), freq="Q")
    idx = pd.concat([events._index(q.year, q.quarter) for q in qs], ignore_index=True)
    idx = idx[(idx["form"] == "SC TO-I") & (idx["filed"] < d)].drop_duplicates("path").sort_values("filed")
    idx["accession"] = idx["path"].str.extract(r"/([\d-]+)\.txt$")[0]
    prev = idx.groupby("cik")["filed"].shift()
    ev = idx[(prev.isna() | (idx["filed"] - prev > pd.Timedelta(days=365)))
             & (idx["filed"] >= d - pd.DateOffset(months=3))]
    tmap = tickers()
    rows = []
    for r in ev.drop_duplicates("cik", keep="last").itertuples():
        sym = tmap.get(int(r.cik))
        if not sym:
            continue
        t = tape(sym, d)
        if not t or t["close"] < 2 or t["dv"] < CFG["min_dollar_volume"]:
            continue
        f = facts_asof(int(r.cik), d)
        mcap = t["close"] * shares_now(f, sym, d)[0]
        if not (1e8 <= mcap <= 1e10):
            continue
        title = tender_title(int(r.cik), r.accession)
        if not is_common_title(title):
            continue
        rows.append({"ticker": sym, "cik": int(r.cik), "dv": t["dv"],
                     "why": f"own tender offer (SC TO-I {r.accession}) filed {r.filed:%Y-%m-%d}; "
                            f"cover: {title[-80:].strip()}; market value ${mcap / 1e6:,.0f}M"})
    return rows[-SLEEVES["buyback_tender"]["max"]:]


US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
                "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split())


def otc_list() -> pd.DataFrame:
    """SEC's ticker list with exchanges (current; fine for a forward-only sleeve)."""
    from buffett.freshness import HEADERS, _get, _sec_limiter
    r = _get("https://www.sec.gov/files/company_tickers_exchange.json", _sec_limiter, HEADERS)
    if r is None:
        raise SystemExit("SEC ticker/exchange list not reachable")
    j = r.json()
    df = pd.DataFrame(j["data"], columns=j["fields"])
    return df[df["exchange"] == "OTC"].drop_duplicates("cik")


def company_profile(cik: int) -> dict:
    from buffett.freshness import HEADERS, SUBMISSIONS_URL, _get, _sec_limiter
    r = _get(SUBMISSIONS_URL.format(cik=int(cik)), _sec_limiter, HEADERS)
    if r is None:
        return {}
    j = r.json()
    addr = (j.get("addresses") or {}).get("business") or {}
    return {"sic": str(j.get("sic") or ""), "state": addr.get("stateOrCountry") or ""}


DARK_FORMS = ("25", "25-NSE", "15-12B", "15-12G", "15-15D", "15F-12B", "15F-12G", "15F-15D")


def going_dark(cik: int, d: pd.Timestamp) -> bool:
    """A delisting notice (Form 25) or a notice that SEC reporting stops (Form 15) in the two years before d.
    Added 2 Jan 2027 after MAPS, picked for the first otc_netnet cohort, said it will file a Form 15 in January 2027:
    a company about to stop reporting can't be followed, which the sleeve's 'SEC-reporting' rule meant to require.
    Fix applies from the February 2027 cohort; the January cohort is kept as formed (add-only)."""
    from buffett import freshness
    f = freshness.filings(int(cik))
    if f is None:
        return True          # can't check, so don't pick
    f = f[(f["filed"] < d) & (f["filed"] >= d - pd.Timedelta(days=730))]
    return bool(f["form"].isin(DARK_FORMS).any())


def form_otc_netnet(d: pd.Timestamp) -> list[dict]:
    O = otc_list()
    with ThreadPoolExecutor(6) as ex:
        F = list(ex.map(lambda c: facts_asof(int(c), d), O["cik"]))
    rows = []
    for (cik, name, sym), f in zip(O[["cik", "name", "ticker"]].itertuples(index=False), F):
        if not f.get("last_10k") or f["last_10k"] < d - pd.Timedelta(days=455):
            continue
        ncav = f.get("current_assets", np.nan) - f.get("liabilities", np.nan)
        if not (np.isfinite(ncav) and ncav > 0 and np.isfinite(f["shares"]) and f["shares"] > 0):
            continue
        burn = max(-(f["ocf"] if np.isfinite(f["ocf"]) else 0.0), 0.0)
        if burn > ncav / 2:
            continue
        rows.append({"cik": int(cik), "ticker": sym, "name": name, "f": f, "ncav": ncav})
    out = []
    for r in rows:
        t = tape(r["ticker"], d)
        if not t or t["close"] < 0.10 or t["dv"] < 5e3:
            continue
        shares, reverse = shares_now(r["f"], r["ticker"], d)
        mcap = t["close"] * shares
        if reverse or mcap < 3e6 or mcap >= r["ncav"]:
            continue
        out.append({**r, "dv": t["dv"], "mcap": mcap, "ratio": mcap / r["ncav"]})
    out.sort(key=lambda r: r["ratio"])
    picks = []
    for r in out:
        prof = company_profile(r["cik"])
        if prof.get("sic") == "6770" or prof.get("state", "") not in US_STATES:
            continue
        if going_dark(r["cik"], d):
            continue
        picks.append({"ticker": r["ticker"], "cik": r["cik"], "dv": r["dv"],
                      "why": f"OTC, {r['name']}: market value ${r['mcap'] / 1e6:,.1f}M vs net current assets "
                             f"${r['ncav'] / 1e6:,.1f}M ({r['ratio']:.2f}x); last 10-K {r['f']['last_10k']:%Y-%m-%d}; "
                             f"{prof.get('state')}, SIC {prof.get('sic')}"})
        if len(picks) >= SLEEVES["otc_netnet"]["max"]:
            break
    return picks


def large_caps(d: pd.Timestamp) -> list[dict]:
    """Large and mega caps worth at least $10B (momentum may be NaN for a short price history; the momentum
    sleeves drop those)."""
    if d in _large:
        return _large[d]
    u = universe()
    u = u[u["scalemarketcap"].isin(["5 - Large", "6 - Mega"])]
    rows = []
    for r in u.itertuples():
        t = tape(r.ticker, d)
        if not t:
            continue
        f = facts_asof(int(r.cik), d)
        mcap = t["close"] * shares_now(f, r.ticker, d)[0]
        if not (mcap >= 1e10):
            continue
        a = f.get("assets", np.nan)
        rows.append({"ticker": r.ticker, "cik": int(r.cik), "dv": t["dv"], "momentum": t["momentum"], "mcap": mcap,
                     "gpa": f.get("gross_profit", np.nan) / a if a and a > 0 else np.nan,
                     "roa": f.get("net_income", np.nan) / a if a and a > 0 else np.nan,
                     "liab_assets": f.get("liabilities", np.nan) / a if a and a > 0 else np.nan,
                     "ret3m": t["ret3m"], "sector": r.sector, "sic": r.siccode})
    _large[d] = rows
    return rows


_large: dict = {}


def form_momentum(d: pd.Timestamp) -> list[dict]:
    rows = [dict(r, why=f"12-1 month return {r['momentum']:+.0%}") for r in large_caps(d) if np.isfinite(r["momentum"])]
    rows.sort(key=lambda x: -x["momentum"])
    return [{k: r[k] for k in ("ticker", "cik", "dv", "momentum", "why")} for r in rows[:SLEEVES["momentum_large"]["max"]]]


def form_barbell(d: pd.Timestamp) -> list[dict]:
    """Rule fixed before the first cohort (2026-12-20), same as run_barbell.py: quality = mean percentile of
    gross profit/assets and net income/assets (missing = middle); drop the bottom 20%; top 30 by momentum,
    weighted by market cap, 70% of the cohort. The cash_biotech picks share 20% equally. SPY holds 10%."""
    L = pd.DataFrame(large_caps(d))
    if not L.empty:
        L = L[np.isfinite(L["momentum"])]
    picks = []
    if not L.empty:
        L["quality"] = (L["gpa"].rank(pct=True).fillna(0.5) + L["roa"].rank(pct=True).fillna(0.5)) / 2
        L = L[L["quality"] > L["quality"].quantile(0.2)].nlargest(SLEEVES["spy_barbell"]["max"], "momentum")
        for r in L.itertuples():
            picks.append({"ticker": r.ticker, "cik": r.cik, "dv": r.dv, "part": "momentum",
                          "weight": 0.7 * r.mcap / L["mcap"].sum(),
                          "why": f"12-1 month return {r.momentum:+.0%}, quality pct {r.quality:.0%}"})
    bio = form_biotech(d, CFG["min_dollar_volume"])
    for r in bio:
        picks.append({"ticker": r["ticker"], "cik": r["cik"], "dv": r["dv"], "part": "biotech",
                      "weight": 0.2 / len(bio), "why": r["why"]})
    spy_w = 0.1 + (0.0 if bio else 0.2) + (0.0 if len(L) else 0.7)   # an empty part parks in SPY
    picks.append({"ticker": "SPY", "cik": 0, "dv": 1e10, "part": "spy", "weight": spy_w, "why": "index ballast"})
    return picks


# ---------------------------------------------------------------- dormant panic sleeves

def spy_panic(d: pd.Timestamp) -> tuple[bool, float]:
    t = tape("SPY", d)
    r = t["ret3m"] if t else np.nan
    return bool(np.isfinite(r) and r <= PANIC_SPY_3M), r


def form_panic(d: pd.Timestamp, jm: bool) -> list[dict]:
    """run_panic.py, low-debt variant: $10B+ names in the top half by quality (mean percentile of gross
    profit/assets and ROA, missing = middle) and the lower half by liabilities/assets, down 30%+ over 3 months.
    jm (Jonathan's version): no Technology sector, no airlines."""
    L = pd.DataFrame(large_caps(d))
    if L.empty:
        return []
    L["quality"] = (L["gpa"].rank(pct=True).fillna(0.5) + L["roa"].rank(pct=True).fillna(0.5)) / 2
    L = L[(L["quality"] >= L["quality"].median()) & (L["liab_assets"] <= L["liab_assets"].median())
          & (L["ret3m"] <= PANIC_DROP_3M)]
    if jm:
        L = L[(L["sector"] != "Technology") & ~L["sic"].isin(AIRLINE_SIC)]
    L = L.nsmallest(SLEEVES["panic_buyer"]["max"], "ret3m")
    return [{"ticker": r.ticker, "cik": int(r.cik), "dv": r.dv,
             "why": f"down {r.ret3m:.0%} in 3 months, quality pct {r.quality:.0%}, liabilities {r.liab_assets:.0%} of assets"}
            for r in L.itertuples()]


def annual_history(cik: int, d: pd.Timestamp) -> pd.DataFrame:
    """Fiscal-year figures from EDGAR companyfacts filed before d (latest filing of each year wins)."""
    data = fetch.fetch_companyfacts(cik, refresh=False) or {}
    g = data.get("facts", {}).get("us-gaap", {})
    tags = {"revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
            "netinc": ["NetIncomeLoss"], "opinc": ["OperatingIncomeLoss"],
            "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "Depreciation"],
            "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"]}
    cols = {}
    for k, names in tags.items():
        for t in names:
            rows = [r for r in g.get(t, {}).get("units", {}).get("USD", [])
                    if r.get("fp") == "FY" and "start" in r and pd.Timestamp(r["filed"]) < d
                    and 330 <= (pd.Timestamp(r["end"]) - pd.Timestamp(r["start"])).days <= 380]
            if rows:
                ser = {}
                for r in sorted(rows, key=lambda r: r["filed"]):
                    ser[pd.Timestamp(r["end"]).year] = float(r["val"])
                cols[k] = pd.Series(ser)
                break
    return pd.DataFrame(cols).sort_index()


def form_panic_value(d: pd.Timestamp) -> list[dict]:
    """run_value_watchlist.py rules on EDGAR data: steady business (last 5 fiscal years filed, at least 4:
    revenue never down >10% in a year, profit every year, operating-margin std < 5 points), not financial,
    real estate, tech or airline, $250k+/day; buy if market cap <= median owner earnings (NI + D&A - capex)
    / 10% + net cash (cash + short-term investments - debt)."""
    u = universe()
    u = u[~u["sector"].isin(VALUE_EXCL_SECTORS) & ~u["siccode"].isin(AIRLINE_SIC)]
    rows = []
    for r in u.itertuples():
        t = tape(r.ticker, d)
        if not t or t["dv"] < CFG["min_dollar_volume"]:
            continue
        h = annual_history(int(r.cik), d)
        if not {"revenue", "netinc", "opinc"} <= set(h.columns):
            continue
        h = h.dropna(subset=["revenue", "netinc", "opinc"]).tail(5)
        if len(h) < 4 or h.index[-1] < d.year - 2:
            continue
        rev = h["revenue"].values
        if (rev <= 0).any() or (rev[1:] / rev[:-1] - 1 < -0.10).any() or (h["netinc"] <= 0).any():
            continue
        if (h["opinc"] / h["revenue"]).std() >= 0.05:
            continue
        z = lambda c: h[c].fillna(0) if c in h else 0.0
        oe = float(np.median(h["netinc"] + z("da") - z("capex")))
        if oe <= 0:
            continue
        f = facts_asof(int(r.cik), d)
        debt = f.get("debt", np.nan)
        net = np.nan_to_num(f["cash"]) + np.nan_to_num(f["sti"]) - np.nan_to_num(debt)
        low = oe / 0.10 + net
        mcap = t["close"] * shares_now(f, r.ticker, d)[0]
        if low > 0 and 0 < mcap <= low:
            rows.append({"ticker": r.ticker, "cik": int(r.cik), "dv": t["dv"], "p_low": mcap / low,
                         "why": f"market cap {mcap / low:.2f}x the low end of its value range"})
    rows.sort(key=lambda x: x["p_low"])
    return rows[:SLEEVES["panic_value"]["max"]]


def form(d: pd.Timestamp) -> None:
    for name, fn in [("lazy_10k", lambda: form_lazy(d)),
                     ("cash_biotech", lambda: form_biotech(d, CFG["min_dollar_volume"])),
                     ("cash_biotech_small", lambda: form_biotech(d, 5e4)),
                     ("momentum_large", lambda: form_momentum(d)),
                     ("buyback_tender", lambda: form_buyback_tender(d)),
                     ("otc_netnet", lambda: form_otc_netnet(d)),
                     ("spy_barbell", lambda: form_barbell(d)),
                     ("panic_buyer", lambda: form_panic(d, jm=False)),
                     ("panic_buyer_jm", lambda: form_panic(d, jm=True)),
                     ("panic_value", lambda: form_panic_value(d))]:
        if f"{d:%Y-%m}" < SLEEVES[name].get("start", ""):
            continue
        if SLEEVES[name].get("panic"):
            hit, r3 = spy_panic(d)
            if not hit:
                print(name, f"dormant (SPY 3-month return {r3:+.1%})")
                continue
        out = SH / name / f"{d:%Y-%m}.json"
        if out.exists():          # cohorts are add-only: never rewrite one
            print(name, "exists")
            continue
        picks = fn()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"sleeve": name, "formed": f"{d:%Y-%m-%d}", "hold_months": SLEEVES[name]["hold"],
                                   "benchmark": SLEEVES[name]["bench"], "picks": picks}, indent=1, default=float))
        print(name, len(picks), "picks")


# ---------------------------------------------------------------- marking

def mark_cohort(c: dict) -> dict | None:
    d0 = pd.Timestamp(c["formed"])
    end = d0 + pd.DateOffset(months=c["hold_months"])
    bp = px(c["benchmark"])
    if bp is None or bp.index[-1] <= d0:
        return None
    upto = min(end, bp.index[-1])
    rets, wts = [], []
    for p in c["picks"]:
        s = px(p["ticker"])
        if s is None:
            continue
        a = s.loc[s.index > d0, "adjclose"]
        if a.empty:
            continue
        held = a.loc[:upto]
        r = float(held.iloc[-1] / a.iloc[0] - 1) - 2 * side_cost(p.get("dv", 1e9))
        rets.append(r)
        wts.append(p.get("weight", 1.0))
    b = bp.loc[bp.index > d0, "adjclose"]
    bench = float(b.loc[:upto].iloc[-1] / b.iloc[0] - 1)
    return {"formed": c["formed"], "n": len(rets), "ret": float(np.average(rets, weights=wts)) if rets else 0.0,
            "median": float(np.median(rets)) if rets else np.nan, "bench": bench, "done": upto >= end}


def mark() -> None:
    L = ["# Shadow sleeves (paper only, no money)", "",
         "Each monthly cohort: equal weight (spy_barbell: its stated weights), bought at the first close after formation, after round-trip costs; "
         "an empty cohort holds cash at 0%. Benchmark over the same days.", ""]
    for name, cfg in SLEEVES.items():
        files = sorted((SH / name).glob("*.json"))
        rows = [m for f in files if (m := mark_cohort(json.loads(f.read_text())))]
        L += [f"## {name} (hold {cfg['hold']} months, vs {cfg['bench']})", ""]
        if not rows:
            L += ["Dormant: forms only in a month when SPY is down 10%+ over 3 months; none yet." if cfg.get("panic")
                  else "No cohort priced yet.", ""]
            continue
        L += ["| Formed | Names | Return so far | Median name | Benchmark | Ahead | Finished |", "|---|---|---|---|---|---|---|"]
        for m in rows:
            L.append(f"| {m['formed']} | {m['n']} | {m['ret']:+.1%} | {m['median']:+.1%} | {m['bench']:+.1%} | "
                     f"{'yes' if m['ret'] > m['bench'] else 'no'} | {'yes' if m['done'] else 'no'} |")
        L.append("")
    (SH / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", action="store_true")
    ap.add_argument("--date")
    a = ap.parse_args()
    if a.form:
        d = pd.Timestamp(a.date) if a.date else pd.Timestamp.now().normalize()
        form(d)
    else:
        mark()


if __name__ == "__main__":
    main()
