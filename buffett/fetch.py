"""Data ingestion: S&P 500 universe, SEC EDGAR companyfacts, Yahoo monthly prices.

Raw downloads are cached under DATA_DIR so re-runs are cheap.
"""
from __future__ import annotations

import gzip
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from urllib.parse import quote

DATA_DIR = Path(os.environ.get("BUFFETT_DATA_DIR", Path.home() / ".cache" / "buffett-engine"))
# SEC asks automated clients to identify themselves. Override with your own contact.
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "BuffettEngine research script admin@example.com")
SP500_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"


class RateLimiter:
    """Simple thread-safe limiter; SEC allows at most 10 requests/second."""

    def __init__(self, per_second: float):
        self.interval = 1.0 / per_second
        self.lock = threading.Lock()
        self.next_time = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            if self.next_time > now:
                time.sleep(self.next_time - now)
            self.next_time = max(now, self.next_time) + self.interval


_sec_limiter = RateLimiter(8)
_yahoo_limiter = RateLimiter(4)


def load_sp500(refresh: bool = False) -> pd.DataFrame:
    path = DATA_DIR / "sp500_constituents.csv"
    if refresh or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(SP500_URL, timeout=30)
        r.raise_for_status()
        path.write_bytes(r.content)
    df = pd.read_csv(path)
    df["CIK"] = df["CIK"].astype(int)
    return df


def _get(url: str, limiter: RateLimiter, headers: dict, params: dict | None = None, tries: int = 4):
    for attempt in range(tries):
        limiter.wait()
        try:
            r = requests.get(url, headers=headers, params=params, timeout=60)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            return r
        if r.status_code == 404:
            return None
        time.sleep(2 ** attempt + (5 if r.status_code == 429 else 0))
    return None


def fetch_companyfacts(cik: int, refresh: bool = False) -> dict | None:
    path = DATA_DIR / "companyfacts" / f"CIK{cik:010d}.json.gz"
    if path.exists() and not refresh:
        with gzip.open(path, "rt") as f:
            return json.load(f)
    r = _get(COMPANYFACTS_URL.format(cik=cik), _sec_limiter,
             {"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"})
    if r is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        f.write(r.text)
    return r.json()


def fetch_prices(symbol: str, start: str = "2010-01-01", refresh: bool = False) -> dict | None:
    """Monthly prices plus split events from Yahoo's public chart endpoint.

    Yahoo's `close` is split-adjusted (not dividend-adjusted); the split events
    let us rebuild the as-traded price to pair with as-reported share counts.
    """
    ysym = symbol.replace(".", "-")
    path = DATA_DIR / "prices" / f"{ysym.replace('^', '_')}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    params = {
        "period1": int(pd.Timestamp(start).timestamp()),
        "period2": int(time.time()),
        "interval": "1mo",
        "events": "split,div",
    }
    r = _get(YAHOO_CHART_URL.format(symbol=quote(ysym)), _yahoo_limiter, {"User-Agent": "Mozilla/5.0"}, params)
    if r is None:
        return None
    data = r.json()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def fetch_all(universe: pd.DataFrame, workers: int = 6, prices: bool = True) -> None:
    ciks = sorted(set(universe["CIK"]))
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(fetch_companyfacts, ciks))
        if prices:
            list(ex.map(fetch_prices, universe["Symbol"]))


if __name__ == "__main__":
    uni = load_sp500()
    t = time.time()
    fetch_all(uni)
    print(f"fetched {len(uni)} companies in {time.time() - t:.0f}s into {DATA_DIR}")
