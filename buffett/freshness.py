"""Freshness check (backlog 23, v1.4, 24 Dec 2026): a buy must rest on the company's newest reports.

The 17 Dec 2026 small-cap picks were valued from annual reports up to ten months old. eGain's earnings
release of 3 Sep 2026 had already guided to a loss for the year, which the pick never saw. From v1.4:

* Every pick records `read_through`: the filing date of the newest report its analyst read.
* The analyst is given the newest 10-K or 10-Q, the newest earnings release (8-K item 2.02, including
  the press-release exhibit, which carries results and guidance), and the 8-Ks since then.
* The fund buys a pick only if no 10-K, 10-Q or earnings release was filed after `read_through` and up to
  the buy day. A pick without `read_through`, or a company whose filings cannot be listed, is not bought.
* From v1.5 (config every_filing_from): every filing of any form after `read_through` must also be in the
  reading ledger (buffett/reads.py, paper/reads.csv) before a buy, a value-based sale or a value change.

The EDGAR submissions API lists filings with their 8-K item numbers; every date used is capped at the
as-of date, so backtests dated in the past never see later filings.
"""
from __future__ import annotations

import re

import pandas as pd
from bs4 import BeautifulSoup

from buffett.fetch import DATA_DIR, SEC_USER_AGENT, _get, _sec_limiter

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FULL_TEXT_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}.txt"
HEADERS = {"User-Agent": SEC_USER_AGENT}
PERIODIC = {"10-K", "10-K/A", "10-KT", "10-Q", "10-Q/A", "20-F", "40-F"}
_cache: dict[int, pd.DataFrame | None] = {}


def filings(cik: int) -> pd.DataFrame | None:
    """All recent filings of a company: form, items, filed, accession. None if EDGAR cannot be reached."""
    if cik in _cache:
        return _cache[cik]
    r = _get(SUBMISSIONS_URL.format(cik=int(cik)), _sec_limiter, HEADERS)
    if r is None:
        _cache[cik] = None
        return None
    rec = r.json()["filings"]["recent"]
    df = pd.DataFrame({"form": rec["form"], "items": rec.get("items", [""] * len(rec["form"])),
                       "filed": pd.to_datetime(rec["filingDate"]), "accession": rec["accessionNumber"]})
    _cache[cik] = df.sort_values("filed").reset_index(drop=True)
    return _cache[cik]


def is_earnings(f: pd.Series) -> bool:
    return f["form"] in ("8-K", "8-K/A") and "2.02" in str(f["items"])


def must_read(cik: int, asof: pd.Timestamp) -> dict | None:
    """The newest periodic report and the newest earnings release filed on or before asof."""
    df = filings(cik)
    if df is None:
        return None
    df = df[df["filed"] <= asof]
    per = df[df["form"].isin(PERIODIC)].tail(1)
    ern = df[df.apply(is_earnings, axis=1)].tail(1) if len(df) else df
    out = {"periodic": per.iloc[0].to_dict() if len(per) else None,
           "earnings": ern.iloc[0].to_dict() if len(ern) else None}
    dates = [x["filed"] for x in out.values() if x]
    out["newest"] = max(dates) if dates else None
    return out


def stale_reason(read_through, cik: int | None, d: pd.Timestamp, every_filing: bool = False) -> str | None:
    """Why a pick may not be bought (or valued, or sold on its value) on day d, or None if its read is
    current. every_filing=True (v1.5): any filing of any form after read_through that is not in the
    reading ledger also makes it wait."""
    if not read_through:
        return "the pick does not record which filings were read (no read_through)"
    if cik is None:
        return "no SEC CIK for the symbol, so its newest filings cannot be checked"
    m = must_read(cik, d)
    if m is None:
        return "EDGAR filing list could not be fetched"
    if m["newest"] is not None and m["newest"] > pd.Timestamp(read_through):
        late = [f"{x['form']}{' (earnings)' if k == 'earnings' else ''} filed {x['filed']:%Y-%m-%d}"
                for k, x in m.items() if k in ("periodic", "earnings") and x and x["filed"] > pd.Timestamp(read_through)]
        return f"read through {read_through} but {', '.join(late)}: needs a re-read"
    if every_filing:
        from buffett import reads
        u = reads.unread(cik, read_through, d)
        if u is None:
            return "EDGAR filing list could not be fetched"
        if len(u):
            sample = ", ".join(f"{f.form} filed {f.filed:%Y-%m-%d}" for f in u.tail(4).itertuples())
            return f"{len(u)} filing(s) since {read_through} not yet read ({sample})"
    return None


def raw_filing(cik: int, acc: str) -> str | None:
    """The complete submission (every document and exhibit) as EDGAR serves it; cached."""
    local = DATA_DIR / "fresh" / f"{cik}_{acc}.txt"
    if local.exists():
        return local.read_text()
    r = _get(FULL_TEXT_URL.format(cik=int(cik), acc=acc), _sec_limiter, HEADERS)
    if r is None:
        return None
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(r.text)
    return r.text


def _pdf_text(body: str) -> str:
    """Text of a uuencoded PDF document (annual reports to shareholders often come only as a PDF)."""
    import binascii
    import io
    m = re.search(r"^begin \d{3} [^\n]*\n(.*?)^end", body, re.M | re.S)
    if not m:
        return ""
    data = bytearray()
    for line in m.group(1).splitlines():
        if not line or line == "`":
            continue
        try:
            data += binascii.a2b_uu(line)
        except binascii.Error:
            nbytes = (((ord(line[0]) - 32) & 63) * 4 + 5) // 3
            data += binascii.a2b_uu(line[:nbytes])
    try:
        import logging
        from pypdf import PdfReader
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        text = "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(bytes(data))).pages).strip()
    except Exception:
        text = ""
    if len(text) < 200:
        text = _ocr_pdf(bytes(data)) or text   # scanned exhibits (signature pages, sales tables) have no text layer
    return text


def _ocr_pdf(data: bytes) -> str:
    """OCR a PDF with pdftoppm + tesseract when they are installed; "" otherwise."""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    if not data or not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return ""
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "x.pdf"
        pdf.write_bytes(data)
        try:
            subprocess.run(["pdftoppm", "-r", "200", "-png", str(pdf), str(Path(d) / "p")], check=True,
                           capture_output=True, timeout=600)
        except Exception:
            return ""
        pages = []
        for png in sorted(Path(d).glob("p-*.png")):
            r = subprocess.run(["tesseract", str(png), "-", "--psm", "6"], capture_output=True, text=True, timeout=300)
            pages.append(r.stdout)
        return "\n".join(pages).strip()


def _documents(cik: int, acc: str, every: bool = False) -> list[tuple[str, str]]:
    """(type, plain text) of each document in a filing. every=True keeps every text document and
    exhibit (v1.5); otherwise only the periodic report, 8-K and EX-99 exhibits."""
    raw = raw_filing(cik, acc)
    if raw is None:
        return []
    out = []
    for m in re.finditer(r"<DOCUMENT>(.*?)</DOCUMENT>", raw, re.S):
        body = m.group(1)
        typ = re.search(r"<TYPE>([^\n<]+)", body)
        typ = typ.group(1).strip() if typ else ""
        if every:
            fn = re.search(r"<FILENAME>([^\n<]+)", body)
            fn = fn.group(1).strip().lower() if fn else ""
            is_pdf = fn.endswith(".pdf")
            skip = (typ.startswith(("GRAPHIC", "ZIP", "EXCEL", "JSON", "EX-101")) or typ == "XML"
                    or typ.endswith((".SCH", ".CAL", ".DEF", ".LAB", ".PRE"))
                    or fn.endswith((".jpg", ".jpeg", ".gif", ".png", ".zip", ".xlsx", ".xls", ".js", ".css", ".json"))
                    or (not is_pdf and re.search(r"^begin \d{3} ", body, re.M)))
            if skip:
                continue          # images, spreadsheets, encoded binaries
            if fn.endswith(".pdf"):
                text = _pdf_text(body)
                # never drop a document silently: a reader must see that this exhibit had no readable text
                out.append((typ, text or "(PDF document: no text could be extracted or OCR'd; read it by hand)"))
                continue
        elif not (typ in PERIODIC or typ.startswith(("8-K", "EX-99"))):
            continue
        soup = BeautifulSoup(body, "lxml")
        for t in soup(["script", "style"]):
            t.decompose()
        for t in soup.find_all(style=re.compile(r"display:\s*none")):
            t.decompose()
        text = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", soup.get_text("\n"))).strip()
        out.append((typ, text))
    return out


def filing_text(cik: int, acc: str, limit: int | None = None, every: bool = False) -> str:
    """The filing's documents as text. With every=True and no limit: every document and exhibit, whole."""
    text = "\n\n".join(f"[{t}]\n{x}" for t, x in _documents(cik, acc, every))
    return text if limit is None else text[:limit]


def recent_reports(cik: int, asof: pd.Timestamp, limits: dict | None = None) -> tuple[dict[str, str], str | None]:
    """Text of everything a buy must rest on, and the read_through date to record with the pick.

    The newest 10-Q (when it is newer than the newest 10-K, which the caller reads separately), the newest
    earnings release with its exhibits, and other 8-Ks of the last 180 days with their exhibits."""
    lim = {"10-Q": 60_000, "earnings": 25_000, "8-K": 30_000, **(limits or {})}
    df = filings(cik)
    if df is None:
        return {}, None
    df = df[df["filed"] <= asof]
    docs, read = {}, []
    q = df[df["form"].isin({"10-Q", "10-Q/A"})].tail(1)
    k = df[df["form"].isin(PERIODIC - {"10-Q", "10-Q/A"})].tail(1)
    if len(k):
        read.append(k.iloc[0]["filed"])      # the caller reads the annual report itself
    if len(q) and (k.empty or q.iloc[0]["filed"] > k.iloc[0]["filed"]):
        docs[f"10-Q filed {q.iloc[0]['filed']:%Y-%m-%d}"] = filing_text(cik, q.iloc[0]["accession"], lim["10-Q"])
        read.append(q.iloc[0]["filed"])
    e = df[df.apply(is_earnings, axis=1)].tail(1) if len(df) else df
    if len(e):
        docs[f"Earnings release (8-K) filed {e.iloc[0]['filed']:%Y-%m-%d}"] = \
            filing_text(cik, e.iloc[0]["accession"], lim["earnings"])
        read.append(e.iloc[0]["filed"])
    other = df[df["form"].isin({"8-K", "8-K/A"}) & (df["filed"] >= asof - pd.Timedelta(days=180))]
    other = other[~other["accession"].isin(e["accession"] if len(e) else [])].tail(6)
    if len(other):
        docs["Other 8-Ks (last 180 days)"] = "\n\n---\n\n".join(
            f"8-K filed {f['filed']:%Y-%m-%d} (items {f['items']})\n" + filing_text(cik, f["accession"], 8000)
            for _, f in other.iterrows())[:lim["8-K"]]
    return docs, (f"{max(read):%Y-%m-%d}" if read else None)
