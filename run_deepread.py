"""Read every small-cap 10-K, deep-read the best, and lock in a paper portfolio of up to 10 picks.

  python run_deepread.py --universe          # build today's small-cap universe (no API key needed)
  python run_deepread.py                     # full run: universe -> triage -> deep read -> picks
  python run_deepread.py --limit 20          # trial run on 20 companies, to measure cost

Universe: every SEC filer with a current ticker, market cap US$5M-2B, price >= $0.50, and either
revenue or positive net current assets. Picks are written to paper/picks_smallcap_<date>.json and
tracked by run_paper.py against IWM. Up to 10 equal slots: unfilled slots stay in cash, because
forcing picks the deep read did not rate 'buy' would defeat the test.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pandas as pd

from buffett import fetch, filings
from buffett import deepread as dr
from run_smallcap import as_traded, first_of, frame, ticker_map
from buffett.valuation import price_frame, split_events

HERE = Path(__file__).parent
RESULTS, PAPER = HERE / "results", HERE / "paper"
DEEP_N, SLOTS = 200, 10
INSTANT_LAG, ANNUAL_LAG = 45, 90   # days after period end before a 10-Q / 10-K is reliably filed


def latest_instant(tag: str, today: pd.Timestamp, tax="us-gaap", unit="USD") -> pd.Series:
    """Most recent quarter-end value already filed, for every filer."""
    out, frames_ = pd.Series(dtype=float), []
    for q in pd.period_range(end=pd.Period(today, "Q"), periods=6, freq="Q")[::-1]:
        if q.end_time + pd.Timedelta(days=INSTANT_LAG) > today:
            continue
        frames_.append(frame(tax, tag, unit, f"CY{q.year}Q{q.quarter}I"))
    for f in frames_:
        out = out.combine_first(f["val"].astype(float))
    return out


def latest_annual(tags: list[str], today: pd.Timestamp) -> pd.Series:
    out = pd.Series(dtype=float)
    for y in (today.year - 1, today.year - 2):
        for t in tags:
            f = frame("us-gaap", t, "USD", f"CY{y}")
            f = f[f["end"] + pd.Timedelta(days=ANNUAL_LAG) <= today]
            out = out.combine_first(f["val"].astype(float))
    return out


def build_universe(today: pd.Timestamp) -> pd.DataFrame:
    ca = latest_instant("AssetsCurrent", today)
    liab = latest_instant("Liabilities", today).combine_first(
        latest_instant("LiabilitiesAndStockholdersEquity", today)
        - latest_instant("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", today)
        .combine_first(latest_instant("StockholdersEquity", today)))
    df = pd.DataFrame({
        "current_assets": ca, "liabilities": liab,
        "cash": latest_instant("CashAndCashEquivalentsAtCarryingValue", today),
        "equity": latest_instant("StockholdersEquity", today),
        "shares": latest_instant("EntityCommonStockSharesOutstanding", today, "dei", "shares")
        .combine_first(latest_instant("CommonStockSharesOutstanding", today, "us-gaap", "shares")),
        "revenue": latest_annual(["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                                  "SalesRevenueNet"], today),
        "net_income": latest_annual(["NetIncomeLoss", "ProfitLoss"], today),
    })
    df["ncav"] = df["current_assets"] - df["liabilities"]
    names = frame("us-gaap", "AssetsCurrent", "USD", f"CY{today.year - 1}Q4I")[["name", "loc"]]
    df = df.join(names, how="left")
    tickers = ticker_map()
    df["ticker"] = [tickers.get(c) for c in df.index]
    df = df[df["ticker"].notna() & (df["shares"] > 0) & ((df["revenue"] > 0) | (df["ncav"] > 0))]

    def price(sym):
        raw = fetch.fetch_prices(sym, start=f"{today.year - 1}-01-01", refresh=True)
        px = price_frame(raw)
        return as_traded(px, split_events(raw), today) if not px.empty else None

    with ThreadPoolExecutor(4) as ex:
        df["price"] = list(ex.map(price, df["ticker"]))
    df["mcap"] = df["price"] * df["shares"]
    df = df[(df["price"] >= 0.5) & df["mcap"].between(5e6, 2e9)].copy()
    # Don't pay to read companies whose shares trade too thinly to buy.
    with ThreadPoolExecutor(4) as ex:
        df["dollar_volume"] = list(ex.map(dollar_volume, df["ticker"]))
    unknown = int(df["dollar_volume"].isna().sum())
    if unknown > 0.05 * len(df):
        raise SystemExit(f"Yahoo failed on {unknown} of {len(df)} volume checks; run again later")
    # The few Yahoo couldn't answer are dropped too: the fund can't buy what it can't price.
    print(f"liquidity: {int((df['dollar_volume'] < MIN_DOLLAR_VOLUME).sum())} below "
          f"${MIN_DOLLAR_VOLUME:,.0f}/day and {unknown} unknown dropped of {len(df)}", flush=True)
    df = df[df["dollar_volume"] >= MIN_DOLLAR_VOLUME].copy()
    df.index.name = "cik"
    return df.reset_index()


def recent_text(cik: int, idx: pd.DataFrame, today: pd.Timestamp) -> tuple[str, str | None]:
    """What happened after the annual report (v1.4): the newest 10-Q, the newest earnings release with
    its press-release exhibit (results and guidance) and later 8-Ks; and the read_through date."""
    from buffett import freshness
    docs, read_through = freshness.recent_reports(cik, today)
    return "\n\n".join(f"=== {k} ===\n{v}" for k, v in docs.items()), read_through


def dollar_volume(sym: str) -> float | None:
    """30-day average daily dollar volume, to skip stocks the fund could not trade. Goes through the
    shared Yahoo rate limiter with retries; 0 when Yahoo has no such ticker (404: untradeable), None
    only when Yahoo kept failing (counted by the caller, which stops if there are many)."""
    import time
    import requests
    params = {"period1": int((pd.Timestamp.now() - pd.Timedelta(days=50)).timestamp()),
              "period2": int(time.time()), "interval": "1d"}
    for attempt in range(5):
        fetch._yahoo_limiter.wait()
        try:
            r = requests.get(fetch.YAHOO_CHART_URL.format(symbol=sym.replace(".", "-")), params=params,
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return 0.0
        if r.status_code != 200:
            time.sleep(2 ** attempt + (10 if r.status_code == 429 else 0))
            continue
        try:
            res = r.json()["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            px = pd.DataFrame({"close": q["close"], "volume": q.get("volume")}).dropna().tail(30)
        except (KeyError, IndexError, TypeError, ValueError):
            return 0.0
        return float((px["close"] * px["volume"]).mean()) if len(px) else 0.0
    return None


MIN_DOLLAR_VOLUME = 250_000   # same floor as the paper fund (paper/fund/config.json)


def load_doc(cik: int) -> tuple[str, dict] | None:
    k = filings.list_10ks(cik, n=1)
    if not k:
        return None
    text = filings.filing_text(cik, k[0])
    if len(text) < 5000:
        return None
    return dr.pack_document(filings.split_sections(text), text), k[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", action="store_true", help="only build and save the universe")
    ap.add_argument("--limit", type=int, help="trial run on the first N companies")
    ap.add_argument("--resume", action="store_true",
                    help="re-collect the last 48h of finished batches instead of paying for new ones")
    a = ap.parse_args()
    today = pd.Timestamp(date.today())
    stamp = f"{today:%Y-%m-%d}"
    RESULTS.mkdir(exist_ok=True)

    uni = build_universe(today)
    uni.to_csv(RESULTS / f"deepread_universe_{stamp}.csv", index=False)
    print(f"universe: {len(uni)} small caps", flush=True)
    if a.universe:
        return
    if a.limit:
        uni = uni.head(a.limit)

    import anthropic
    client = anthropic.Anthropic()
    cos = {int(r["cik"]): r.to_dict() for _, r in uni.iterrows()}
    with ThreadPoolExecutor(6) as ex:
        docs = dict(zip(cos, ex.map(load_doc, cos)))
    docs = {c: d for c, d in docs.items() if d}
    for c, (_, k) in docs.items():
        cos[c].update(filed=k["filed"], period=k["period"])
    print(f"10-Ks loaded: {len(docs)}", flush=True)

    if a.resume:
        triage, u1 = dr.collect(client, dr.recent_batches(client, "t-"))
    else:
        triage, u1 = dr.run_batch(client, [dr.triage_request(cos[c], d) for c, (d, _) in docs.items()])
    tri = {int(k[2:]): v for k, v in triage.items()}
    ranked = sorted(tri, key=lambda c: dr.triage_rank(tri[c]), reverse=True)[:DEEP_N]
    print(f"triage done: {len(tri)} read, {u1}", flush=True)

    tri = {c: v for c, v in tri.items() if c in docs}
    ranked = sorted(tri, key=lambda c: dr.triage_rank(tri[c]), reverse=True)[:DEEP_N]
    if a.resume:
        deep, u2 = dr.collect(client, dr.recent_batches(client, "d-"))
        deep = {k: v for k, v in deep.items() if int(k[2:]) in cos}
    else:
        from buffett import events
        idx = events.recent_index(today)
        with ThreadPoolExecutor(6) as ex:
            recent = dict(zip(ranked, ex.map(lambda c: recent_text(c, idx, today), ranked)))
        for c in ranked:
            cos[c]["read_through"] = recent[c][1]
        deep, u2 = dr.run_batch(client, [dr.deep_request(cos[c], docs[c][0], tri[c], recent[c][0]) for c in ranked])
    rows = []
    for k, v in deep.items():
        c = int(k[2:])
        p = cos[c]["price"]
        rows.append({**{x: cos[c].get(x) for x in ("cik", "ticker", "name", "loc", "price", "mcap", "ncav")},
                     **{f"triage_{x}": tri[c][x] for x in ("hidden_value_score", "business_quality",
                                                          "distress_risk", "category", "thesis")},
                     **v, "upside_base": v["value_per_share_base"] / p - 1, "key_risks": "; ".join(v["key_risks"])})
    out = pd.DataFrame(rows).sort_values(["verdict", "conviction", "upside_base"], ascending=[True, False, False])
    out.to_csv(RESULTS / f"deepread_{stamp}.csv", index=False)

    buys = out[out["verdict"] == "buy"].sort_values(["conviction", "upside_base"], ascending=False).head(SLOTS)
    # Batch API is half price. Haiku $0.10/$0.50, Opus $4/$20 per million tokens (standard).
    cost = 0.5 * (u1["input_tokens"] * 0.10 + u1["output_tokens"] * 0.50
                  + u2["input_tokens"] * 4 + u2["output_tokens"] * 20) / 1e6
    batch = {
        "batch": f"smallcap-{stamp}", "date": stamp, "benchmark": "IWM", "slots": SLOTS,
        "picked_by": f"{dr.TRIAGE_MODEL} triage of {len(tri)} small-cap 10-Ks, {dr.DEEP_MODEL} deep read of "
                     f"top {len(deep)}; run_deepread.py",
        "rules": "Up to 10 equal slots; empty slots held as cash at 0%. Entry at the close on the pick date.",
        "api_cost_usd": round(cost, 2),
        "picks": [{"symbol": r["ticker"], "reason": f"{r['hidden_value']} Catalyst: {r['catalyst']}",
                   "value_low": r["value_per_share_low"], "value_base": r["value_per_share_base"],
                   "conviction": int(r["conviction"]), "read_through": cos[int(r["cik"])].get("read_through")}
                  for _, r in buys.iterrows()],
    }
    if a.limit:  # trial runs measure cost; they never create a paper-portfolio batch
        (RESULTS / f"deepread_trial_{stamp}.json").write_text(json.dumps(batch, indent=1) + "\n")
        print(f"trial: {len(buys)} would-be picks; API cost about ${cost:.2f}")
        return
    path = PAPER / f"picks_smallcap_{stamp}.json"
    if path.exists():
        raise SystemExit(f"{path} already exists; past picks are never edited")
    path.write_text(json.dumps(batch, indent=1) + "\n")
    print(f"{len(buys)} picks -> {path}; API cost about ${cost:.2f}")


if __name__ == "__main__":
    main()
