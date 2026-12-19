# Blinded backtest of the Partnership engine (Sharadar, June 2017-2025)

**INVALID (found 19 Dec 2026): look-ahead bug.** The workout list was built from EDGAR quarter indexes without capping at the test date, so all five picks (ENOC, TPTX, DICE, KDNY, VERV) were takeovers announced 2-4 weeks after the June date. Generals were also crowded out of the reads by hidden assets. Kept for the record; see blind_partnership.md for the corrected run.

Each June the engine read blinded filings (no names, tickers or calendar years) for that date's candidates: up to 55 generals/hidden assets (least trap-like first) and 8 workouts through the kill filter, up to 12 survivors through the analyst, then the bear case. Picks sized by the live portfolio rules, held 12 months; unfilled weight earns T-bills. Delisted names count (acquisition price, or half the last trade).

| June | Picks | Picks + T-bills | All candidates (mean) | Candidates (median) | IWM |
|---|---|---|---|---|---|
| 2017 | ENOC +35% | +3.7% | +22.4% | +4.5% | +19.3% |
| 2018 | (cash) | +2.1% | -17.0% | -10.0% | -10.0% |
| 2019 | (cash) | +1.5% | -24.3% | -28.4% | -2.0% |
| 2020 | (cash) | -0.1% | +151.7% | +98.3% | +63.5% |
| 2021 | (cash) | +0.0% | -4.5% | -5.6% | -16.5% |
| 2022 | TPTX +123% | +12.2% | -0.0% | -15.7% | -2.0% |
| 2023 | DICE2 +58%, KDNY +60% | +13.4% | +11.4% | +7.4% | +14.0% |
| 2024 | (cash) | +4.7% | +3.7% | +0.4% | +1.7% |
| 2025 | VERV +132% | +13.5% | +46.3% | +22.6% | +43.3% |

Compound per year: engine +5.5%, all candidates +13.5%, IWM +9.9%.

## Did each AI step help?

- Kill filter, killed: 165 reads, median +4.3%, mean +19.3%, lost >30% 21%
- Kill filter, survived: 398 reads, median +2.8%, mean +14.4%, lost >30% 18%
- Analyst pass (after quote and bear checks): 7 reads, median +58.3%, mean +59.9%, lost >30% 0%
- Analyst fail: 101 reads, median +1.7%, mean +7.6%, lost >30% 22%

API cost about $28.77.

Hindsight can only flatter these picks: treat a win as a ceiling and a loss as decisive. The forward paper fund decides.
