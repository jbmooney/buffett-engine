"""Phase 3: read the top 25's 10-Ks with Claude, then combine everything into a buy list.

Usage:
  python run_phase3.py                 # fetch 10-Ks, score with Claude (needs API credentials), combine
  python run_phase3.py --packs-only    # just fetch 10-Ks and write short evidence packs, no API calls
  python run_phase3.py --combine-only  # re-combine from results/phase3_assessments/*.json

Credentials: `ant auth login`, or set ANTHROPIC_API_KEY. A full run is 25 requests of
roughly 40-60k input tokens each.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import fetch, filings

OUT = Path(__file__).parent / "results"
ASSESS = OUT / "phase3_assessments"
PACKS = OUT / "phase3_evidence_packs"
REQUIRED_MOS = {"wide": 0.25, "narrow": 0.40, "none": None}   # none = never a buy
MOAT_WORDS = re.compile(r"(?i)\b(compet\w*|retention|renew\w*|switching|network|patent\w*|licen[cs]\w*|"
                        r"pricing|price increase\w*|market share|scale|proprietary|barrier\w*|recurring)\b")


def buyback_timing(symbol: str, months: pd.DataFrame, yearly: pd.DataFrame) -> float:
    """Did management buy more stock in years when it was cheap relative to value?

    Each fiscal year gets the percentile (0-1, within the company's own history) of its
    average discount to intrinsic value. The score is the buyback-weighted average
    percentile minus 0.5: positive = more buying in cheaper-than-usual years."""
    m = months[(months.symbol == symbol) & (months.intrinsic_value > 0)].copy()
    y = yearly[yearly.symbol == symbol]
    if m.empty or y["buybacks"].fillna(0).sum() <= 0:
        return np.nan
    m["month"] = pd.to_datetime(m["month"])
    rows = []
    for _, r in y.dropna(subset=["period_end"]).iterrows():
        end = pd.Timestamp(r["period_end"])
        d = m[(m.month > end - pd.Timedelta(days=365)) & (m.month <= end)]["discount"]
        if len(d) and pd.notna(r["buybacks"]):
            rows.append((r["buybacks"], d.mean()))
    if len(rows) < 4:
        return np.nan
    w, d = np.array(rows).T
    pct = pd.Series(d).rank(pct=True).to_numpy()
    return float(np.average(pct, weights=w) - 0.5) if w.sum() > 0 else np.nan


def quant_context(r: pd.Series, v: pd.Series | None, timing: float) -> dict:
    q = {k: (round(float(r[k]), 3) if isinstance(r[k], (int, float, np.floating)) and pd.notna(r[k]) else r[k])
         for k in ["roic_median", "roe_median", "gross_margin_median", "sga_to_gross_profit_median",
                   "capex_to_net_income_median", "debt_to_earnings_median", "retained_earnings_test_ratio",
                   "flag_goodwill_growth", "flag_sbc_to_net_income_median"] if k in r}
    q["phase1_tests_passed"] = f"{r.passed}/{r.evaluated}"
    if v is not None:
        q["discount_to_owner_earnings_value"] = round(float(v.discount_to_iv), 3) if pd.notna(v.discount_to_iv) else None
    q["buyback_timing_vs_value"] = None if np.isnan(timing) else round(timing, 3)
    return q


def evidence_pack(sections: dict[str, str], words: int = 2000) -> str:
    """Short excerpt for quick human (or in-session) review; the API run uses full sections."""
    biz = sections["item1_business"].split()
    head = " ".join(biz[:900])
    paras = [" ".join(p.split()) for p in sections["item1_business"].split("\n\n")]
    hits = [p for p in paras if len(p) > 120 and MOAT_WORDS.search(p) and p not in head]
    moat = " ".join(" ".join(hits).split()[:600])
    risks = "\n".join("- " + h for h in filings.risk_headings(sections["item1a_risks"], 20))
    mdna = " ".join(sections["item7_mdna"].split()[:500])
    return f"BUSINESS:\n{head}\n\nMOAT-RELATED PASSAGES:\n{moat}\n\nRISK HEADINGS:\n{risks}\n\nMD&A OPENING:\n{mdna}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--packs-only", action="store_true")
    ap.add_argument("--combine-only", action="store_true")
    ap.add_argument("--effort", default="high")
    args = ap.parse_args()

    ranked = pd.read_csv(OUT / "ranked_main.csv").head(args.top)
    val = pd.read_csv(OUT / "phase2_valuation.csv").set_index("symbol")
    months = pd.read_csv(OUT / "phase2_backtest_months.csv")
    yearly = build_yearly_buybacks(ranked)
    uni = fetch.load_sp500().set_index("Symbol")
    ASSESS.mkdir(parents=True, exist_ok=True)
    PACKS.mkdir(parents=True, exist_ok=True)

    if not args.combine_only:
        client = None
        if not args.packs_only:
            import anthropic
            from buffett import analyzer
            client = anthropic.Anthropic()
        for _, r in ranked.iterrows():
            cik = int(uni.at[r.symbol, "CIK"])
            tenks = filings.list_10ks(cik, 2)
            if not tenks:
                print(f"{r.symbol}: no 10-K found")
                continue
            sections = filings.split_sections(filings.filing_text(cik, tenks[0]))
            prior = filings.split_sections(filings.filing_text(cik, tenks[1]))["item7_mdna"] if len(tenks) > 1 else ""
            v = val.loc[r.symbol] if r.symbol in val.index else None
            q = quant_context(r, v, buyback_timing(r.symbol, months, yearly))
            (PACKS / f"{r.symbol}.txt").write_text(
                f"{r['name']} ({r.symbol}) 10-K filed {tenks[0]['filed']}\n{tenks[0]['url']}\n\n"
                f"QUANT: {json.dumps(q, default=str)}\n\n{evidence_pack(sections)}\n")
            print(f"{r.symbol}: 10-K {tenks[0]['filed']}, sections (words) "
                  f"{ {k: len(s.split()) for k, s in sections.items()} }")
            if client is None:
                continue
            prompt = analyzer.build_prompt(r.symbol, r["name"], sections, prior, q)
            result, info = analyzer.assess(client, prompt, args.effort)
            if result is None:
                print(f"  {r.symbol}: no assessment ({info})")
                continue
            (ASSESS / f"{r.symbol}.json").write_text(json.dumps(
                {"symbol": r.symbol, "filing": tenks[0], "source": f"{analyzer.MODEL} via API",
                 "usage": info, **result.model_dump()}, indent=1))
    combine(ranked, val)


def build_yearly_buybacks(ranked: pd.DataFrame) -> pd.DataFrame:
    from buffett import normalize
    uni = fetch.load_sp500().set_index("Symbol")
    rows = []
    for _, r in ranked.iterrows():
        p, _ = normalize.annual_panel(fetch.fetch_companyfacts(int(uni.at[r.symbol, "CIK"])), r.sub_industry)
        rows.append(p[["period_end", "buybacks"]].assign(symbol=r.symbol))
    return pd.concat(rows)


def combine(ranked: pd.DataFrame, val: pd.DataFrame) -> None:
    rows = []
    for _, r in ranked.iterrows():
        f = ASSESS / f"{r.symbol}.json"
        a = json.loads(f.read_text()) if f.exists() else {}
        v = val.loc[r.symbol] if r.symbol in val.index else None
        width = a.get("moat_width")
        need = REQUIRED_MOS.get(width) if width else None
        if need is not None and a.get("moat_trend") == "eroding":
            need = min(need + 0.10, 0.50)  # a shrinking moat needs a bigger cushion
        disc = float(v.discount_to_iv) if v is not None and pd.notna(v.discount_to_iv) else np.nan
        buy_price = v.intrinsic_value_per_share * (1 - need) if need is not None and v is not None else np.nan
        if not a:
            verdict = "not assessed"
        elif need is None:
            verdict = "no moat: pass"
        elif disc >= need:
            verdict = "BUY"
        elif disc >= 0:
            verdict = "watch: below value, not enough margin"
        else:
            verdict = "watch: above value"
        rows.append({"symbol": r.symbol, "name": r["name"], "phase1_rank": r["rank"],
                     "phase1_passed": f"{r.passed}/{r.evaluated}", "moat_width": width,
                     "moat_trend": a.get("moat_trend"), "moat_sources": ", ".join(
                         f"{m['kind']} ({m['strength']})" for m in a.get("moat_sources", []) if m["strength"] in ("moderate", "strong")),
                     "management_candor": a.get("management_candor"), "capital_allocation": a.get("capital_allocation"),
                     "circle_of_competence": a.get("circle_of_competence"), "overall_score": a.get("overall_score"),
                     "red_flags": "; ".join(a.get("accounting_red_flags", [])),
                     "intrinsic_value_per_share": v.intrinsic_value_per_share if v is not None else np.nan,
                     "price": v.price if v is not None else np.nan, "discount_to_iv": disc,
                     "required_margin_of_safety": need, "buy_below": buy_price, "verdict": verdict,
                     "assessed_by": a.get("source")})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "phase3_buy_list.csv", index=False)
    write_report(df)


def write_report(df: pd.DataFrame) -> None:
    order = {"BUY": 0, "watch: below value, not enough margin": 1, "watch: above value": 2}
    df = df.assign(_o=df.verdict.map(order).fillna(3)).sort_values(["_o", "discount_to_iv"], ascending=[True, False])
    src = df.assessed_by.dropna().unique()
    L = ["# Phase 3 results: moat, management and the buy list", "",
         "Required margin of safety: wide moat 25%, narrow 40%, plus 10 points if the moat is eroding; "
         "no moat means no buy.", "", f"Assessed by: {'; '.join(src)}", "",
         "| Ticker | Moat | Trend | Score | Mgmt candor | Capital allocation | Value/share | Price | Discount | Buy below | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.iterrows():
        L.append(f"| {r.symbol} | {r.moat_width} | {r.moat_trend} | {r.overall_score} | {r.management_candor} | "
                 f"{r.capital_allocation} | ${r.intrinsic_value_per_share:,.0f} | ${r.price:,.0f} | {r.discount_to_iv:+.0%} | "
                 f"${r.buy_below:,.0f} | {r.verdict} |")
    L += ["", "## Moat sources and red flags", ""]
    for _, r in df.iterrows():
        L.append(f"- **{r.symbol}**: {r.moat_sources or 'none rated moderate+'}."
                 + (f" Red flags: {r.red_flags}." if r.red_flags else ""))
    (OUT / "phase3_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
