"""Quote checker: every claim the AI makes must quote the filing, so check the quotes are really there.

A quote counts as found when, after normalising case, whitespace, curly quotes and dashes, it appears in
the source text, or when at least 80% of its 6-word runs do (this allows for an ellipsis or a
line break inside a table). Anything else is treated as made up.

  python -m buffett.quotecheck      # check the Phase 3 assessments against their evidence packs
"""
from __future__ import annotations

import json
import re
from pathlib import Path

_TRANS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
                        "\xa0": " "})


def normalise(text: str) -> str:
    text = text.translate(_TRANS).lower()
    text = re.sub(r"[^a-z0-9$%.,'\- ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def found(quote: str, source_norm: str, run: int = 6, share: float = 0.8) -> bool:
    q = normalise(quote).replace("...", " ").strip(" .")
    if not q:
        return False
    if q in source_norm:
        return True
    words = q.split()
    if len(words) < run:
        return False
    grams = [" ".join(words[i:i + run]) for i in range(len(words) - run + 1)]
    return sum(g in source_norm for g in grams) / len(grams) >= share


def quotes_in(obj) -> list[str]:
    """Every value under a key named 'quote', anywhere in a nested structure."""
    if isinstance(obj, dict):
        return [v for k, v in obj.items() if k == "quote" and isinstance(v, str) and v.strip()] + \
            [q for k, v in obj.items() if k != "quote" for q in quotes_in(v)]
    if isinstance(obj, list):
        return [q for v in obj for q in quotes_in(v)]
    return []


def check(obj, source: str) -> dict:
    """{'quotes': n, 'found': k, 'share': k/n, 'missing': [...]} for every quote in obj."""
    src = normalise(source)
    qs = quotes_in(obj)
    missing = [q for q in qs if not found(q, src)]
    n = len(qs)
    # No quotes at all is no evidence at all: share 0, so a pass without quotes is dropped.
    return {"quotes": n, "found": n - len(missing), "share": (n - len(missing)) / n if n else 0.0,
            "missing": missing}


def filing_text(url: str) -> str:
    import warnings
    from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
    from .fetch import SEC_USER_AGENT, _get, _sec_limiter
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    r = _get(url, _sec_limiter, {"User-Agent": SEC_USER_AGENT})
    return BeautifulSoup(r.text, "lxml").get_text(" ") if r is not None else ""


if __name__ == "__main__":
    # The evidence packs are excerpts, so check against the full 10-K each pack links to (line 2).
    here = Path(__file__).resolve().parent.parent / "results"
    rows = []
    for f in sorted((here / "phase3_assessments").glob("*.json")):
        pack = here / "phase3_evidence_packs" / f"{f.stem}.txt"
        if pack.exists():
            rows.append((f.stem, check(json.loads(f.read_text()), filing_text(pack.read_text().splitlines()[1].strip()))))
    total = sum(r["quotes"] for _, r in rows)
    print(f"{len(rows)} assessments, {total} quotes, {total - sum(len(r['missing']) for _, r in rows)} found in the 10-K")
    for s, r in rows:
        if r["missing"]:
            print(f"\n{s}: {r['found']}/{r['quotes']} found")
            for q in r["missing"]:
                print(f"  not in filing: {q[:160]}")
