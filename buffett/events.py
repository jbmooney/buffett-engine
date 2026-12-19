"""Workouts finder: corporate events from SEC filing indexes (the early partnership's "workouts").

Tender offers, going-private transactions, merger proxies, spin-off registrations and
liquidation/dissolution proxies filed recently. Also fetches a company's latest 10-Q and
recent 8-Ks so the reader sees what happened after the annual report.
"""
from __future__ import annotations

import re

import pandas as pd
from bs4 import BeautifulSoup

from .fetch import DATA_DIR, SEC_USER_AGENT, _get, _sec_limiter

FULL_INDEX = "https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.idx"
EVENT_FORMS = {
    "SC TO-T": "third-party tender offer", "SC TO-I": "issuer tender offer (buyback by tender)",
    "SC 13E3": "going-private transaction", "SC 14D9": "target's response to a tender offer",
    "DEFM14A": "definitive merger proxy", "PREM14A": "preliminary merger proxy",
    "DEFM14C": "merger information statement", "10-12B": "spin-off registration",
    "10-12G": "spin-off / new registration",
    # S-4 is left out on purpose: the acquirer files it, so the index would name the buyer, not the target.
}
DISSOLUTION = re.compile(r"plan of (complete )?(liquidation|dissolution)", re.I)
HEADERS = {"User-Agent": SEC_USER_AGENT}


def _index(y: int, q: int) -> pd.DataFrame:
    path = DATA_DIR / "index" / f"form_{y}Q{q}.idx"
    if not path.exists() or pd.Timestamp.now().to_period("Q") == pd.Period(f"{y}Q{q}"):
        r = _get(FULL_INDEX.format(y=y, q=q), _sec_limiter, HEADERS)
        if r is None:
            return pd.DataFrame()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(r.text)
    rows = []
    for line in path.read_text().splitlines()[10:]:
        m = re.match(r"^(.+?)\s{2,}(.+?)\s{2,}(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)\s*$", line)
        if m:
            rows.append({"form": m.group(1).strip(), "company": m.group(2).strip(), "cik": int(m.group(3)),
                         "filed": pd.Timestamp(m.group(4)), "path": m.group(5)})
    return pd.DataFrame(rows)


def recent_index(today: pd.Timestamp, days: int = 120) -> pd.DataFrame:
    qs = pd.period_range(end=pd.Period(today, "Q"), periods=2, freq="Q")
    idx = pd.concat([_index(q.year, q.quarter) for q in qs], ignore_index=True)
    # Capped at today: a run dated in the past (the blinded backtests) must not see later filings.
    return idx[(idx["filed"] >= today - pd.Timedelta(days=days)) & (idx["filed"] <= today)]


def find_workouts(today: pd.Timestamp, days: int = 120) -> pd.DataFrame:
    """One row per subject company with its most recent event filing."""
    idx = recent_index(today, days)
    ev = idx[idx["form"].isin(EVENT_FORMS)].copy()
    # Dissolution plans arrive as ordinary proxies; keep only those whose text says so (checked later).
    ev["event"] = ev["form"].map(EVENT_FORMS)
    ev = ev.sort_values("filed").drop_duplicates("cik", keep="last")
    return ev


def find_dissolutions(today: pd.Timestamp, ciks, days: int = 120) -> pd.DataFrame:
    """Liquidations and dissolutions put to a vote in an ordinary proxy (PRE 14A / DEF 14A), which the
    event forms above miss: read each recent proxy of the given companies and keep those that propose
    a plan of liquidation or dissolution (backlog 34)."""
    idx = recent_index(today, days)
    px = idx[idx["form"].isin(["PRE 14A", "DEF 14A", "PRER14A", "DEFA14A"]) & idx["cik"].isin(set(ciks))]
    px = px.sort_values("filed").drop_duplicates("cik", keep="last")
    hits = px[[is_dissolution(doc_text(p, 60_000)) for p in px["path"]]].copy()
    hits["event"] = "plan of liquidation or dissolution put to a shareholder vote"
    return hits


def doc_text(path: str, limit: int = 150_000) -> str:
    """Plain text of a full submission (.txt), cached."""
    local = DATA_DIR / "events" / path.replace("/", "_")
    if local.exists():
        return local.read_text()[:limit]
    r = _get(f"https://www.sec.gov/Archives/{path}", _sec_limiter, HEADERS)
    if r is None:
        return ""
    raw = r.text
    # Keep the first document only (exhibits after it are mostly boilerplate).
    m = re.search(r"<DOCUMENT>(.*?)</DOCUMENT>", raw, re.S)
    soup = BeautifulSoup(m.group(1) if m else raw, "lxml")
    text = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", soup.get_text("\n"))).strip()
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(text)
    return text[:limit]


def recent_filings(cik: int, today: pd.Timestamp, idx: pd.DataFrame) -> dict:
    """Latest 10-Q and the 8-Ks of the last 120 days for one company (from the index)."""
    own = idx[idx["cik"] == cik].sort_values("filed")
    tenq = own[own["form"] == "10-Q"].tail(1)
    eightk = own[own["form"] == "8-K"].tail(6)
    return {"10-Q": tenq["path"].tolist(), "8-K": eightk["path"].tolist()}


def is_dissolution(text: str) -> bool:
    return bool(DISSOLUTION.search(text[:60_000]))
