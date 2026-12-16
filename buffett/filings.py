"""Phase 3 input: fetch the latest 10-K for a company and cut out Items 1, 1A and 7."""
from __future__ import annotations

import re
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

from buffett.fetch import DATA_DIR, SEC_USER_AGENT, _get, _sec_limiter

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
HEADERS = {"User-Agent": SEC_USER_AGENT}
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


def list_10ks(cik: int, n: int = 2) -> list[dict]:
    r = _get(SUBMISSIONS_URL.format(cik=cik), _sec_limiter, HEADERS)
    if r is None:
        return []
    recent = r.json()["filings"]["recent"]
    out = []
    for form, acc, doc, date, period in zip(recent["form"], recent["accessionNumber"], recent["primaryDocument"],
                                            recent["filingDate"], recent["reportDate"]):
        if form == "10-K":
            out.append({"accession": acc, "document": doc, "filed": date, "period": period,
                        "url": ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", ""), doc=doc)})
            if len(out) == n:
                break
    return out


def filing_text(cik: int, filing: dict) -> str:
    path = DATA_DIR / "10k" / f"{cik}_{filing['accession']}.txt"
    if path.exists():
        return path.read_text()
    r = _get(filing["url"], _sec_limiter, HEADERS)
    if r is None:
        return ""
    soup = BeautifulSoup(r.content, "lxml")
    for t in soup(["script", "style"]):
        t.decompose()
    for t in soup.find_all(style=re.compile(r"display:\s*none")):
        t.decompose()  # inline XBRL header block
    text = soup.get_text("\n")
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return text


def _fuzzy(words: str) -> str:
    """Match a heading even when the HTML split it mid-word ("B\nusiness", "RIS\nK FACTORS")."""
    return r"\s*".join(re.escape(ch) for ch in words.replace(" ", ""))


def _item(num: str, title: str = "") -> str:
    # "Item 1A.", "ITEM 1.A.", "Item 1A:" followed by the section title.
    n = r"\.?\s*".join(num)
    return rf"^[ \t]*item\s*{n}(?![0-9a-z])\s*[\.:\-–—]?\s*{_fuzzy(title) if title else '[A-Z]'}"


SECTIONS = {
    "item1_business": ("(?im)" + _item("1", "business"), "(?im)" + _item("1a", "risk")),
    "item1a_risks": ("(?im)" + _item("1a", "risk factors"), "(?im)" + "|".join(
        [_item("1b", "unresolved"), _item("1c", "cybersecurity"), _item("2", "properties")])),
    "item7_mdna": ("(?im)" + _item("7", "management"),
                   "(?im)" + "|".join([_item("7a", "quantitative"), _item("8", "financial")])),
}
# Some filers drop the "Item N" label from the body heading; fall back to the bare title.
TITLE_ONLY = {
    "item1_business": (r"(?im)^[ \t]*business[ \t]*$", r"(?im)^[ \t]*risk\s*factors[ \t]*$"),
    "item1a_risks": (r"(?im)^[ \t]*risk\s*factors[ \t]*$",
                     r"(?im)^[ \t]*(unresolved\s*staff\s*comments|cybersecurity|properties)[ \t]*$"),
    "item7_mdna": (r"(?im)^[ \t]*management.{0,3}s\s*discussion\s*and\s*analysis[^\n]{0,80}$",
                   r"(?im)^[ \t]*(quantitative\s*and\s*qualitative\s*disclosures?|financial\s*statements\s*and\s*supplementary)[^\n]{0,60}$"),
}
MIN_WORDS = 500


def _longest(text: str, start_pat: str, end_pat: str) -> str:
    best = ""
    end_re = re.compile(end_pat)
    for m in re.finditer(start_pat, text):
        e = end_re.search(text, m.end())
        chunk = text[m.start(): e.start() if e else m.start() + 200_000]
        if len(chunk) > len(best):
            best = chunk
    return best.strip()


def split_sections(text: str) -> dict[str, str]:
    """The table of contents repeats each heading, so take the longest start->end span."""
    out = {}
    for name, (start_pat, end_pat) in SECTIONS.items():
        # Stop at whichever comes first: the next "Item N" heading or the next bare title.
        end_any = end_pat + "|" + TITLE_ONLY[name][1].removeprefix("(?im)")
        best = _longest(text, start_pat, end_any)
        if len(best.split()) < MIN_WORDS:
            alt = _longest(text, *TITLE_ONLY[name])
            if len(alt.split()) > len(best.split()):
                best = alt
        out[name] = best
    return out


def risk_headings(risks: str, limit: int = 60) -> list[str]:
    """Risk-factor headings are the short standalone sentences; keep them as an index."""
    heads = []
    for para in risks.split("\n\n"):
        p = " ".join(para.split())
        if 40 <= len(p) <= 400 and p.endswith(".") and p[0].isupper() and len(heads) < limit:
            heads.append(p)
    return heads
