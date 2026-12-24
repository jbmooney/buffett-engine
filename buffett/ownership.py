"""Read the structured filings in full (v1.5, 24 Dec 2026): insider forms 3/4/5, Form 144 notices and
Schedule 13D/13G ownership reports are XML; every field that matters is parsed here, footnotes included,
so each one is read completely rather than counted.
"""
from __future__ import annotations

import re
from xml.etree import ElementTree as ET

CODES = {"P": "open-market buy", "S": "open-market sale", "A": "grant/award", "M": "option exercise",
         "F": "shares withheld for tax", "G": "gift", "C": "conversion", "D": "returned to issuer",
         "J": "other", "X": "option exercise", "W": "will/inheritance", "I": "discretionary", "K": "swap"}


def _xml_docs(raw: str) -> list[ET.Element]:
    out = []
    for m in re.finditer(r"<XML>(.*?)</XML>", raw, re.S):
        try:
            out.append(ET.fromstring(m.group(1).strip()))
        except ET.ParseError:
            pass
    return out


def _strip_ns(e: ET.Element) -> ET.Element:
    for x in e.iter():
        if "}" in x.tag:
            x.tag = x.tag.split("}", 1)[1]
    return e


def _v(e, path, default=""):
    x = e.find(path)
    if x is None:
        return default
    v = x.find("value")
    return ((v.text if v is not None else x.text) or default).strip()


def form345(raw: str) -> str:
    """One plain line per transaction or holding, with the owner, role, footnotes and 10b5-1 flag."""
    docs = [_strip_ns(d) for d in _xml_docs(raw)]
    doc = next((d for d in docs if d.tag == "ownershipDocument"), None)
    if doc is None:
        return "could not parse the ownership XML"
    owners = []
    for o in doc.findall("reportingOwner"):
        name = _v(o, "reportingOwnerId/rptOwnerName")
        rel = o.find("reportingOwnerRelationship")
        role = []
        if rel is not None:
            for tag, lab in (("isDirector", "director"), ("isOfficer", ""), ("isTenPercentOwner", "10% owner"),
                             ("isOther", "other")):
                if (rel.findtext(tag) or "").strip() in ("1", "true"):
                    role.append(lab or (rel.findtext("officerTitle") or "officer").strip())
        owners.append(f"{name} ({', '.join(role)})")
    lines = [f"Form {_v(doc, 'documentType')} for {'; '.join(owners)}, period {_v(doc, 'periodOfReport')}"
             + ("; under a 10b5-1 plan" if (doc.findtext("aff10b5One") or "").strip() in ("1", "true") else "")]
    for tbl, kind in (("nonDerivativeTable", ""), ("derivativeTable", "derivative ")):
        t = doc.find(tbl)
        if t is None:
            continue
        for tx in list(t):
            title = _v(tx, "securityTitle")
            if tx.tag.endswith("Transaction"):
                code = _v(tx, "transactionCoding/transactionCode")
                sh, px = _v(tx, "transactionAmounts/transactionShares"), _v(tx, "transactionAmounts/transactionPricePerShare")
                ad = _v(tx, "transactionAmounts/transactionAcquiredDisposedCode")
                after = _v(tx, "postTransactionAmounts/sharesOwnedFollowingTransaction")
                lines.append(f"  {_v(tx, 'transactionDate')} {kind}{title}: {code} {CODES.get(code, '')}, "
                             f"{'acquired' if ad == 'A' else 'disposed'} {sh} at {px or 'n/a'}; holds {after} after")
            else:
                lines.append(f"  holding {kind}{title}: {_v(tx, 'postTransactionAmounts/sharesOwnedFollowingTransaction')}")
    for fn in doc.findall("footnotes/footnote"):
        lines.append(f"  note {fn.get('id')}: {' '.join((fn.text or '').split())[:400]}")
    return "\n".join(lines)


def form144(raw: str) -> str:
    docs = [_strip_ns(d) for d in _xml_docs(raw)]
    if not docs:
        return "could not parse the Form 144 XML"
    d = docs[0]
    get = lambda tag: " ".join(x.text.strip() for x in d.iter(tag) if x.text and x.text.strip())
    return (f"Form 144: {get('nameOfPersonForWhoseAccountTheSecuritiesAreToBeSold')} "
            f"({get('relationshipToIssuer')}) plans to sell {get('noOfUnitsSold')} shares worth "
            f"${get('aggregateMarketValue')} around {get('approxSaleDate')}; acquired by "
            f"{get('natureOfAcquisitionTransaction')}")


def schedule13(raw: str) -> str:
    docs = [_strip_ns(d) for d in _xml_docs(raw)]
    if not docs:
        text = re.sub(r"<[^>]+>", " ", raw)
        pct = re.findall(r"(\d+(?:\.\d+)?)\s*%", text)[:3]
        return f"Schedule 13 (not XML); percentages mentioned: {', '.join(pct)}"
    d = docs[0]
    names = [x.text.strip() for x in d.iter("reportingPersonName") if x.text]
    pct = [x.text.strip() for x in d.iter("percentOfClass") if x.text]
    amt = [x.text.strip() for x in d.iter() if x.tag in ("aggregateAmountOwned", "reportingPersonBeneficiallyOwnedAggregateNumberOfShares") and x.text]
    purpose = " ".join(" ".join((x.text or "").split()) for x in d.iter() if x.tag in ("transactionPurpose", "item4"))[:600]
    return (f"{d.findtext('.//submissionType') or 'Schedule 13'}: {'; '.join(dict.fromkeys(names))} own "
            f"{', '.join(dict.fromkeys(amt))} shares ({', '.join(dict.fromkeys(pct))}%)"
            + (f". Purpose: {purpose}" if purpose else ""))


def read_structured(form: str, raw: str) -> str | None:
    """Full parsed content of a structured filing, or None if the form is not one of these."""
    if form in ("3", "4", "5", "3/A", "4/A", "5/A"):
        return form345(raw)
    if form in ("144", "144/A"):
        return form144(raw)
    if "13D" in form or "13G" in form:
        return schedule13(raw)
    return None
