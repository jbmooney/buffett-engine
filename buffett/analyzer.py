"""Phase 3: score moat durability and management from 10-K text with Claude.

Each company gets one request: Items 1 (Business), 1A (Risk Factors) and 7 (MD&A)
of the latest 10-K, plus the prior year's MD&A so the model can compare what
management said with what happened. The answer must match `MoatAssessment`.
"""
from __future__ import annotations

import json
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"


class Evidence(BaseModel):
    claim: str = Field(description="What the filing shows, in one sentence")
    quote: str = Field(description="Short verbatim quote from the filing supporting the claim")


class MoatSource(BaseModel):
    kind: Literal["switching_costs", "network_effects", "intangible_assets", "cost_advantages"]
    strength: Literal["none", "weak", "moderate", "strong"]
    evidence: list[Evidence]


class MoatAssessment(BaseModel):
    how_it_makes_money: str = Field(description="Three sentences, plain English")
    circle_of_competence: Literal["simple", "understandable", "complex"]
    complexity_flags: list[str] = Field(description="Opaque revenue recognition, derivatives reliance, "
                                                     "rapid tech obsolescence, etc. Empty if none")
    moat_sources: list[MoatSource]
    moat_width: Literal["none", "narrow", "wide"]
    moat_trend: Literal["eroding", "stable", "widening"]
    management_candor: Literal["poor", "mixed", "good"]
    candor_evidence: list[Evidence] = Field(description="Admitted mistakes, or results that contradict last year's framing")
    capital_allocation: Literal["poor", "mixed", "good"]
    capital_allocation_notes: str = Field(description="Buybacks, M&A, dividends, reinvestment; flag empire-building")
    inflation_resilience: Literal["low", "medium", "high"]
    inflation_notes: str = Field(description="Does keeping unit volume require heavy ongoing capex? Pricing power?")
    accounting_red_flags: list[str] = Field(description="Rising goodwill, heavy stock comp, adjusted metrics, "
                                                        "non-recurring charges that recur, etc. Empty if none")
    biggest_risk: str
    overall_score: int = Field(description="Durability of the business over 10+ years, 1-10, 10 = best")


SYSTEM = """You are an analyst applying Warren Buffett's qualitative tests to one company's 10-K.
Judge only from the filing text supplied and the quantitative context given; do not rely on memory of
news or stock prices. Every moat or candor judgment must cite evidence with a short verbatim quote.
Be skeptical: marketing language ("leading", "trusted") is not evidence of a moat. Evidence is
concrete: retention or renewal rates, contractual lock-in, regulatory licenses, share of a network,
unit-cost gaps, pricing increases that held volume. "Wide" means the advantage is likely to hold for
10+ years against a well-funded competitor. If a dimension can't be judged from the text, say so in
the notes and choose the more conservative rating."""


def build_prompt(symbol: str, name: str, sections: dict[str, str], prior_mdna: str, quant: dict) -> str:
    return (
        f"Company: {name} ({symbol})\n\n"
        f"Quantitative context from 10 years of filings (computed, reliable):\n{json.dumps(quant, indent=1, default=str)}\n\n"
        f"<item1_business>\n{sections['item1_business']}\n</item1_business>\n\n"
        f"<item1a_risk_factors>\n{sections['item1a_risks']}\n</item1a_risk_factors>\n\n"
        f"<item7_mdna_latest>\n{sections['item7_mdna']}\n</item7_mdna_latest>\n\n"
        f"<item7_mdna_prior_year>\n{prior_mdna}\n</item7_mdna_prior_year>\n\n"
        "Assess the company against the schema."
    )


def assess(client: anthropic.Anthropic, prompt: str, effort: str = "high") -> tuple[MoatAssessment | None, dict]:
    """One structured-output request. Returns (assessment or None, usage/stop info)."""
    msg = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": effort},
        output_format=MoatAssessment,
        # On a safety decline the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    info = {"stop_reason": msg.stop_reason, "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens}
    if msg.stop_reason != "end_turn":
        return None, info
    return msg.parsed_output, info
