# Blinded backtest of the Partnership engine (Sharadar, June 2017-2025)

Each June the engine read blinded filings (no names, tickers or calendar years) for that date's candidates: up to 55 generals/hidden assets (least trap-like first) and 8 workouts through the kill filter, up to 12 survivors through the analyst, then the bear case. Picks sized by the live portfolio rules, held 12 months; unfilled weight earns T-bills. Delisted names count (acquisition price, or half the last trade).

| June | Picks | Picks + T-bills | All candidates (mean) | Candidates (median) | IWM |
|---|---|---|---|---|---|
| 2019 | (cash) | +1.5% | -24.3% | -28.4% | -2.0% |
| 2023 | (cash) | +5.3% | +11.4% | +7.4% | +14.0% |

Compound per year: engine +3.4%, all candidates -8.2%, IWM +5.7%.

## Did each AI step help?

- Kill filter, killed: 2 reads, median +21.8%, mean +21.8%, lost >30% 50%
- Kill filter, survived: 4 reads, median -12.8%, mean -5.5%, lost >30% 50%
- Analyst pass (after quote and bear checks): 0 reads, median +nan%, mean +nan%, lost >30% nan%
- Analyst fail: 4 reads, median -12.8%, mean -5.5%, lost >30% 50%

API cost about $0.85.

Hindsight can only flatter these picks: treat a win as a ceiling and a loss as decisive. The forward paper fund decides.
