"""Reader prompts and output contracts for the Partnership engine (v2).

Framing: a skeptical liquidation and credit analyst in the Graham & Dodd tradition, working the
three early-partnership plays (Generals, Workouts, hidden assets). Two passes:
  1. Kill filter (fast model): try to prove the cheapness is a trap, with verbatim quotes.
  2. Analyst (Opus): only for survivors; conservative value, downside, timeline, evidence quotes.
  3. Bear case (Opus): only for passes; an independent read that argues only how the buy loses 30%+.
All arithmetic arrives precomputed in the <figures> block; the model must not redo it from prose.
"""
from __future__ import annotations

import json

from .deepread import DEEP_MODEL, TRIAGE_MODEL, request

COMMON = """You are a skeptical liquidation and credit analyst working in the tradition of Benjamin Graham and
David Dodd's Security Analysis and the early Buffett Partnership (1956-1969). You are not a stock picker.
You treat a common stock like a distressed bond: what protects the price paid if the business stops
growing tomorrow, or shuts down? Optimize for avoiding permanent loss of capital.

Rules:
- All numbers in <figures> were computed in code from SEC XBRL data. Use them. Do not recompute ratios from
  the filing's prose or tables; if a filing figure seems to contradict <figures>, list it under fields to verify.
- Every factual claim must be backed by a short verbatim quote and the document and section it came from
  (e.g. "10-Q, Liquidity" or "10-K, Note 7"). If you cannot quote it, do not claim it.
- Treat management as potentially hostile to outside shareholders. Ignore guidance, adjectives and
  adjusted metrics. Do not use analyst targets, news sentiment, charts or macro forecasts.
- Judge only from the documents given. If the text is insufficient, say so."""

KILL_SYSTEM = COMMON + """

Your job in this pass is inversion: try to prove the cheapness is a trap. Check each item and mark it
green (no evidence), amber (some concern) or red (clear, quotable evidence):
1. cash_burn: operating losses or cash burn that will erode the asset cushion below the price within 18-24 months
2. near_term_debt: debt maturities, covenants or going-concern language that exceed available unrestricted cash
3. dilution: serial share issuance, active shelf/ATM programs, warrants or convertibles that cap the upside
4. related_parties: insider leases, consulting fees, loans to officers, management agreements with affiliates
5. controlling_holder: a controlling shareholder or dual-class structure with no record of buybacks,
   dividends or asset sales that benefit minorities
6. opacity: pre-revenue R&D, complex derivatives, unauditable or unreachable assets (e.g. held in a
   jurisdiction where minority shareholders cannot enforce claims), recent auditor changes or restatements

Calibration: red means the quoted evidence shows harm that is material relative to the asset cushion
(state the amount where there is one). Ordinary items such as a modest lease from a founder, a founding
family that holds a large stake but pays dividends, or debt that is comfortably covered are amber at most.
Do not mark red for something merely possible."""

ANALYST_SYSTEM = COMMON + """

The kill filter found no red flags. Now classify the situation into one of the early-partnership plays
and value it conservatively:
- general: a quantitative asset bargain, priced well below a conservative liquidating value (haircut NCAV
  is in <figures>; add only assets you can quote, such as land or securities carried below market).
- workout: the outcome depends on a corporate event with a timetable (merger, tender offer, liquidation,
  spin-off, going-private). Value = what holders receive under the documents; give the probability the
  event completes, the value per share if it fails, and the months to payout.
- hidden_asset: assets buried in the notes (real estate at decades-old cost, stakes in listed companies,
  overfunded pensions, tax-loss carryforwards that will actually be used, a sellable subsidiary).
- none: none of the above holds up.

Give a conservative value per share (what you are confident holders can realise) and a downside value per
share (what is left if things go wrong). Pass only if: conservative value >= 1.5 x price, downside value
>= 0.8 x price, and nothing in the documents suggests minority holders will be kept from the value. For
workouts, pass if the expected annualized return after break risk is at least 12%."""

BEAR_SYSTEM = COMMON + """

Another analyst wants to buy this stock; their case is in <bull_case>. Your only job is the bear case:
find every way a buyer at today's price loses 30% or more, and say whether it breaks the bull case's
downside value. Look hardest where buy cases usually fail: debt covenants and maturities, guarantees and
off-balance-sheet commitments, lease liabilities, customer or supplier concentration, related-party
payments that drain the asset cushion, preferred stock or warrants ahead of common, litigation, environmental
or tax claims, assets carried above what a buyer would pay, cash that is restricted or held abroad, and
anything in the latest 10-Q or 8-Ks that the 10-K predates.

Every point needs a verbatim quote. A risk you cannot quote does not count. verdict "drop" only if a quoted
fact shows the downside value is wrong (state your bear value per share and why); otherwise "keep", even if
you list concerns. Do not drop a stock because it is small, illiquid, out of favour or has fallen in price."""

_flag = {"type": "object", "additionalProperties": False,
         "properties": {"status": {"type": "string", "enum": ["green", "amber", "red"]},
                        "quote": {"type": "string"}, "source": {"type": "string"}},
         "required": ["status", "quote", "source"]}
KILL_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {**{k: _flag for k in ("cash_burn", "near_term_debt", "dilution", "related_parties",
                                         "controlling_holder", "opacity")},
                   "hidden_asset_lead": {"type": "string", "description": "Anything worth a deeper read, or 'none'"},
                   "event_lead": {"type": "string", "description": "Any corporate event under way, or 'none'"}},
    "required": ["cash_burn", "near_term_debt", "dilution", "related_parties", "controlling_holder", "opacity",
                 "hidden_asset_lead", "event_lead"],
}
_evidence = {"type": "object", "additionalProperties": False,
             "properties": {"claim": {"type": "string"}, "quote": {"type": "string"}, "source": {"type": "string"}},
             "required": ["claim", "quote", "source"]}
ANALYST_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "play": {"type": "string", "enum": ["general", "workout", "hidden_asset", "none"]},
        "conservative_value_ps": {"type": "number"},
        "downside_value_ps": {"type": "number"},
        "event_probability": {"type": "number", "description": "0-1; 1 for non-workouts"},
        "months_to_realise": {"type": "number"},
        "valuation_basis": {"type": "string"},
        "evidence": {"type": "array", "items": _evidence},
        "fields_to_verify": {"type": "array", "items": {"type": "string"}},
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "rank_score": {"type": "integer", "description": "0-100: attractiveness among passes"},
    },
    "required": ["play", "conservative_value_ps", "downside_value_ps", "event_probability", "months_to_realise",
                 "valuation_basis", "evidence", "fields_to_verify", "verdict", "rank_score"],
}


BEAR_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "bear_value_ps": {"type": "number", "description": "What holders realise per share in the bear case"},
        "points": {"type": "array", "items": _evidence},
        "breaks_downside": {"type": "boolean"},
        "verdict": {"type": "string", "enum": ["drop", "keep"]},
        "summary": {"type": "string"},
    },
    "required": ["bear_value_ps", "points", "breaks_downside", "verdict", "summary"],
}


def _prompt(figures: str, docs: dict[str, str], extra: str = "") -> str:
    body = "\n\n".join(f'<document name="{k}">\n{v}\n</document>' for k, v in docs.items() if v)
    return f"<figures>\n{figures}\n</figures>\n{extra}\n{body}"


def kill_request(cid: str, figures: str, docs: dict[str, str]) -> dict:
    return request(cid, TRIAGE_MODEL, KILL_SYSTEM, KILL_SCHEMA, _prompt(figures, docs), "medium", 6000)


def analyst_request(cid: str, figures: str, docs: dict[str, str], kill: dict) -> dict:
    extra = f"<kill_filter>\n{json.dumps(kill)}\n</kill_filter>"
    return request(cid, DEEP_MODEL, ANALYST_SYSTEM, ANALYST_SCHEMA, _prompt(figures, docs, extra), "high", 32000)


def bear_request(cid: str, figures: str, docs: dict[str, str], bull: dict) -> dict:
    keep = ("play", "conservative_value_ps", "downside_value_ps", "event_probability", "months_to_realise",
            "valuation_basis", "evidence")
    extra = f"<bull_case>\n{json.dumps({k: bull[k] for k in keep if k in bull})}\n</bull_case>"
    return request(cid, DEEP_MODEL, BEAR_SYSTEM, BEAR_SCHEMA, _prompt(figures, docs, extra), "high", 24000)


HARD = ("cash_burn", "near_term_debt", "dilution")
SOFT = ("related_parties", "controlling_holder", "opacity")


def killed(k: dict, source: str) -> bool:
    """Generals/hidden assets: out on any hard red, or on two soft reds. Workouts are judged on the deal
    itself, so the kill filter goes to the analyst as context unless the holder structure is red AND
    something else is (e.g. a squeeze-out by a controlling holder at an unfair price)."""
    red = {f for f in HARD + SOFT if k[f]["status"] == "red"}
    if source == "workout":
        return "controlling_holder" in red and len(red) >= 2
    return bool(red & set(HARD)) or len(red & set(SOFT)) >= 2
