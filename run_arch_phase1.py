"""Point-in-time Phase 1 quality ranks for Architecture C (run_architectures.py), one screen every 31 March.

Same rules as run_backtest.py (S&P 500 members on the date, including companies since acquired or delisted;
only 10-K facts filed by the date; Phase 1 score, then quality tie-break; financials kept apart), but for every
year 2017-2025 and without the DCF step. The retained-earnings test reads the as-traded price from Sharadar
(SEP closeunadj), so delisted companies get it too.

  python run_arch_phase1.py        # writes results/arch/phase1_YYYY.csv (needs ~/.cache/sharadar)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from buffett import fetch, metrics, normalize
from run_backtest import LEGACY, is_financial, members_on, sec_tickers, sic_code
from run_phase1 import quality, score
import run_sharadar_backtest as b

OUT = b.RESULTS / "arch"
DATES = [f"{y}-03-31" for y in range(2017, 2026)]


def sharadar_prices(sym: str, unadj: pd.DataFrame) -> dict | None:
    """Monthly as-traded closes in the Yahoo chart layout buffett.metrics.as_traded_price reads."""
    if not isinstance(sym, str) or sym not in unadj.columns:
        return None
    s = unadj[sym].dropna().resample("MS").first().dropna()
    if s.empty:
        return None
    return {"chart": {"result": [{"timestamp": (s.index.astype("int64") // 10**9).tolist(),
                                  "indicators": {"quote": [{"close": s.tolist()}]}, "events": {}}]}}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sep = pd.read_parquet(b.DATA / "SHARADAR_SEP.parquet", columns=["ticker", "date", "closeunadj"],
                          filters=[("date", ">=", pd.Timestamp("2006-01-01").date())])
    sep["date"] = pd.to_datetime(sep["date"])
    unadj = sep.pivot_table(index="date", columns="ticker", values="closeunadj", aggfunc="last")
    del sep
    tick = sec_tickers()
    legacy = json.loads(LEGACY.read_text())
    cik_to_now = {}
    for t, c in tick.items():
        cik_to_now.setdefault(c, t)
    for as_of in DATES:
        path = OUT / f"phase1_{as_of[:4]}.csv"
        if path.exists():
            continue
        rows = []
        for t in members_on(as_of):
            cik = tick.get(t) or legacy.get(t)
            if not cik:
                continue
            facts = fetch.fetch_companyfacts(int(cik))
            if not facts:
                continue
            panel, _ = normalize.annual_panel(facts, as_of=as_of)
            panel = panel.dropna(subset=["net_income"]) if len(panel) else panel
            if len(panel) < metrics.MIN_YEARS:
                continue
            now = cik_to_now.get(int(cik))
            sym = next((s for s in (t.replace(".", ""), t, now, (now or "").replace(".", ""))
                        if isinstance(s, str) and s in unadj.columns), None)
            res, _ = metrics.evaluate_company(panel, sharadar_prices(sym, unadj))
            res.update({"ticker_then": t, "ticker_now": now, "sharadar": sym, "cik": int(cik),
                        "group": "financials" if is_financial(sic_code(int(cik))) else "main"})
            rows.append(res)
        df = pd.DataFrame(rows).drop_duplicates("cik")
        g = df[df.group == "main"].copy()
        sc = g.apply(lambda r: score(r, metrics.CORE_METRICS), axis=1)
        g["passed"], g["evaluated"] = [s[0] for s in sc], [s[1] for s in sc]
        g["score"] = g["passed"] + 0.5 * (len(metrics.CORE_METRICS) - g["evaluated"])
        g["quality"] = quality(g, {"roic_median": True, "roe_median": True, "gross_margin_median": True,
                                   "debt_to_earnings_median": False, "sga_to_gross_profit_median": False,
                                   "capex_to_net_income_median": False, "retained_earnings_test_ratio": True})
        g = g[g.evaluated >= 5].sort_values(["score", "evaluated", "quality"], ascending=False)
        g.insert(0, "rank", range(1, len(g) + 1))
        g[["rank", "ticker_then", "ticker_now", "sharadar", "cik", "score", "passed", "evaluated", "quality"]] \
            .to_csv(path, index=False)
        print(as_of, len(df), "screened;", "top 5:", g.head(5)["ticker_then"].tolist(), flush=True)


if __name__ == "__main__":
    main()
