"""Reading ledger (v1.5, 24 Dec 2026): every filing of every stock the engine holds, may buy or tracks is
read before any decision on that stock, and each read is written down.

Jonathan, 24 Dec 2026: "I want every filling read. Accurate decisions can't be made without accurate data."

* paper/reads.csv is add-only: one line per filing read, with its accession number, who read it
  ("parser" for the structured insider and ownership forms, which buffett.ownership reads field by field,
  or "claude" for text filings read in full by the weekly, morning or nightly session), a one-line
  summary, and its effect on the value or thesis.
* Each line records its scope: "full", "parsed", or "partial: <sections read>". A partial read is
  written down honestly but does not count: the filing stays unread until someone reads all of it.
* unread() lists every filing of a company, of any form, filed in a window and not yet read in full.
  freshness.stale_reason refuses a buy, a value-based sale or a value change while that list is not
  empty, so a decision cannot rest on a filing nobody read.
* auto_read() reads and logs the structured forms (3/4/5, 144, 13D/13G). Text filings (10-K, 10-Q, 8-K
  with every exhibit, proxies, prospectuses, registration statements and the rest) stay unread until a
  session reads them in full and logs them with log().
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pandas as pd

from buffett import freshness, ownership

ROOT = Path(__file__).resolve().parent.parent
READS = ROOT / "paper" / "reads.csv"
COLUMNS = ["read_on", "symbol", "cik", "accession", "form", "filed", "reader", "scope", "summary", "effect"]
# scope: "full" (every document and exhibit read), "parsed" (structured form, every field read by the parser),
# or "partial: <what was read>". Only full and parsed count as read; a partial read keeps the stock waiting.
COUNTS_AS_READ = ("full", "parsed", "ai")
# "ai": read in full, every page, by the daily AI reader (run_daily_reader.py, approved by Jonathan 24 Dec 2026
# for all ~4,300 universe stocks). For a fund holding or candidate the weekly review still re-reads in full any
# filing the AI judged material before deciding.
LEDGER = ROOT / "paper" / "reader" / "ledger"   # universe-wide reads, one gzipped CSV per month
STRUCTURED = ("3", "4", "5", "3/A", "4/A", "5/A", "144", "144/A")


_ledger_cache: dict = {}


def load() -> pd.DataFrame:
    """The hand ledger (paper/reads.csv) plus the AI reader's monthly ledgers."""
    parts = [pd.read_csv(READS, dtype=str)] if READS.exists() else []
    for f in sorted(LEDGER.glob("*.csv.gz")) if LEDGER.exists() else []:
        key = (f, f.stat().st_mtime)
        if key not in _ledger_cache:
            _ledger_cache[key] = pd.read_csv(f, dtype=str)
        parts.append(_ledger_cache[key])
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(parts, ignore_index=True).fillna("")


def log_bulk(rows: list[dict], month: str) -> None:
    """Append AI-reader rows to paper/reader/ledger/<month>.csv.gz (kept out of reads.csv for size)."""
    if not rows:
        return
    LEDGER.mkdir(parents=True, exist_ok=True)
    f = LEDGER / f"{month}.csv.gz"
    new = pd.DataFrame([{**{k: r.get(k, "") for k in COLUMNS}, "read_on": r.get("read_on") or str(date.today())}
                        for r in rows])
    old = pd.read_csv(f, dtype=str) if f.exists() else pd.DataFrame(columns=COLUMNS)
    out = pd.concat([old, new], ignore_index=True).drop_duplicates("accession", keep="first")
    out.to_csv(f, index=False, compression="gzip")


def log(rows: list[dict]) -> None:
    """Append reads; a filing already in the ledger is not written twice."""
    led = load()
    have = set(led.loc[led["scope"].isin(COUNTS_AS_READ), "accession"])
    new = [r for r in rows if r["accession"] not in have]   # a partial read may later be logged again as full
    if not new:
        return
    first = not READS.exists()
    with READS.open("a", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        if first:
            w.writeheader()
        for r in new:
            w.writerow({**{k: r.get(k, "") for k in COLUMNS}, "read_on": r.get("read_on") or str(date.today())})


def unread(cik: int, since, asof) -> pd.DataFrame | None:
    """Filings of any form filed after `since` and on or before `asof` that the ledger lacks.
    None if EDGAR cannot be reached (callers must treat that as not checked)."""
    df = freshness.filings(cik)
    if df is None:
        return None
    df = df[(df["filed"] > pd.Timestamp(since)) & (df["filed"] <= pd.Timestamp(asof))]
    led = load()
    done = set(led.loc[led["scope"].isin(COUNTS_AS_READ), "accession"])
    return df[~df["accession"].isin(done)]


def is_structured(form: str) -> bool:
    return form in STRUCTURED or "13D" in form or "13G" in form


def auto_read(symbol: str, cik: int, since, asof) -> int:
    """Read and log every structured filing in the window. Returns how many were logged."""
    todo = unread(cik, since, asof)
    if todo is None:
        return 0
    rows = []
    led = load()
    parsed_before = set(led.loc[led["reader"] == "parser", "accession"]) if len(led) else set()
    for f in todo[todo["form"].map(is_structured)].itertuples():
        if f.accession in parsed_before:
            continue                       # 13D cover already parsed; its prose still waits for a full read
        raw = freshness.raw_filing(cik, f.accession)
        if raw is None:
            continue
        text = ownership.read_structured(f.form, raw)
        if not text or text.startswith("could not parse"):
            continue                       # left unread, so a person or session must read it
        # A 13D carries the activist's plans in prose (items 4 and 6, exhibits): parsed, but still to be
        # read in full by a session. Insider forms, 144s and passive 13Gs are fully structured.
        scope = "partial: parsed cover and holdings; prose items not read" if "13D" in f.form else "parsed"
        rows.append({"symbol": symbol, "cik": str(cik), "accession": f.accession, "form": f.form,
                     "filed": f"{f.filed:%Y-%m-%d}", "reader": "parser", "scope": scope,
                     "summary": " | ".join(text.splitlines())[:1500], "effect": insider_effect(text)})
    log(rows)
    return len(rows)


def insider_effect(text: str) -> str:
    """A plain flag for the weekly review: open-market buys and large open-market sales stand out."""
    if ": P open-market buy" in text:
        return "insider open-market buy"
    if ": S open-market sale" in text:
        return "insider open-market sale" + (" (10b5-1 plan)" if "10b5-1" in text else "")
    return "no trade signal"
