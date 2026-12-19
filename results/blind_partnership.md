# Blinded backtest of the Partnership engine (Sharadar, June 2017-2025)

Each June the engine read blinded filings (no names, tickers or calendar years) for that date's candidates: up to 55 generals/hidden assets (least trap-like first) and 8 workouts through the kill filter, up to 12 survivors through the analyst, then the bear case. Picks sized by the live portfolio rules, held 12 months; unfilled weight earns T-bills. Delisted names count (acquisition price, or half the last trade).

| June | Picks | Picks + T-bills | All candidates (mean) | Candidates (median) | IWM |
|---|---|---|---|---|---|
| 2017 | (cash) | +1.1% | +23.0% | +4.7% | +19.3% |
| 2018 | (cash) | +2.1% | -17.8% | -11.6% | -10.0% |
| 2019 | (cash) | +1.5% | -24.6% | -29.3% | -2.0% |
| 2020 | SBBX +9% | +0.6% | +151.6% | +98.3% | +63.5% |
| 2021 | (cash) | +0.0% | -4.3% | -5.7% | -16.5% |
| 2022 | VHC -10% | +1.3% | +0.3% | -15.8% | -2.0% |
| 2023 | (cash) | +5.3% | +11.8% | +7.8% | +14.0% |
| 2024 | (cash) | +4.7% | +4.4% | +0.4% | +1.7% |
| 2025 | (cash) | +3.9% | +46.8% | +23.1% | +43.3% |

Compound per year: engine +2.3%, all candidates +13.6%, IWM +9.9%.

## Did each AI step help?

- Kill filter, killed: 268 reads, median -5.5%, mean +39.6%, lost >30% 32%
- Kill filter, survived: 291 reads, median +1.3%, mean +15.1%, lost >30% 16%
- Analyst pass (after quote and bear checks): 2 reads, median -0.3%, mean -0.3%, lost >30% 0%
- Analyst fail: 106 reads, median +0.9%, mean +14.7%, lost >30% 14%

API cost about $20.02.

Hindsight can only flatter these picks: treat a win as a ceiling and a loss as decisive. The forward paper fund decides.
