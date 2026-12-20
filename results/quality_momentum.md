# Quality plus momentum on US companies over $10B (Sharadar, no search)

No search: the rules are textbook factor definitions fixed before looking (gross profit / assets and
return on assets for quality, 12-1 month return for momentum). Universe: every US company over $10B,
financials included (run_pattern_search.build(large=True)). Top 30 each month, equal weight, held 12
months, round-trip costs; also 50 and cap-weighted versions.

| Rule | Period | Top 30 | Top 50 | Top 30 cap-weighted | All $10B+ equal weight | SPY | Months ahead of SPY (top 30) |
|---|---|---|---|---|---|---|---|
| Quality (gross profit/assets + ROA) | 2017-07 to 2020-12 | +22.5% | +20.1% | +21.3% | +16.7% | +17.6% | 71% |
| Quality (gross profit/assets + ROA) | 2021-01 to 2025-11 | +6.7% | +8.1% | +13.3% | +9.2% | +14.0% | 19% |
| Quality (gross profit/assets + ROA) | All 2017-07 to 2025-11 | +13.3% | +13.0% | +16.7% | +12.3% | +15.5% | 41% |
| Momentum (12-1 month) | 2017-07 to 2020-12 | +25.0% | +21.0% | +27.9% | +16.5% | +17.6% | 67% |
| Momentum (12-1 month) | 2021-01 to 2025-11 | +15.9% | +13.4% | +22.9% | +9.6% | +14.0% | 44% |
| Momentum (12-1 month) | All 2017-07 to 2025-11 | +19.7% | +16.5% | +25.0% | +12.4% | +15.5% | 53% |
| Quality + momentum, equal mix | 2017-07 to 2020-12 | +19.9% | +20.2% | +22.6% | +16.7% | +17.6% | 50% |
| Quality + momentum, equal mix | 2021-01 to 2025-11 | +9.4% | +8.6% | +15.7% | +9.2% | +14.0% | 37% |
| Quality + momentum, equal mix | All 2017-07 to 2025-11 | +13.8% | +13.4% | +18.6% | +12.3% | +15.5% | 43% |
| Quality + momentum + low volatility | 2017-07 to 2020-12 | +14.3% | +14.9% | +17.2% | +16.7% | +17.6% | 48% |
| Quality + momentum + low volatility | 2021-01 to 2025-11 | +5.1% | +4.5% | +6.9% | +9.2% | +14.0% | 22% |
| Quality + momentum + low volatility | All 2017-07 to 2025-11 | +8.9% | +8.8% | +11.2% | +12.3% | +15.5% | 33% |

Averages of monthly cohorts with overlapping 12-month holds (not compound yearly returns).

## Checks on the one rule that beat SPY: momentum, top 30, equal weight

January cohorts only (no overlap), 12 months after costs:

| Start | Momentum top 30 | SPY |
|---|---|---|
| 2018-01 | -2.8% | -4.6% |
| 2019-01 | +34.3% | +31.2% |
| 2020-01 | +67.9% | +18.3% |
| 2021-01 | -2.9% | +28.7% |
| 2022-01 | -20.1% | -18.2% |
| 2023-01 | +3.0% | +26.2% |
| 2024-01 | +79.2% | +24.9% |
| 2025-01 | +50.6% | +17.7% |

Compound: momentum +21.4% a year, SPY +14.2%. Ahead in 5 of 8 years, but behind by 25-30 points in 2021 and 2023.

How much rests on a few names (all monthly cohorts, average 12-month return): all names +19.7%; without NVDA
+19.2%; without the top 3 contributors (AppLovin, Nvidia, Palantir) +16.6%; without the top 10 +12.1%
(below SPY's +15.5%). Most-held names: NVDA, CVNA, AMD, Block, APP, TSLA, ANET, DKNG, PLTR, TEAM.

Reading: plain large-cap momentum is the first rule in all our tests that beat SPY over 2017-2025, in both
halves. It is a textbook factor (published 1993), not found by searching. But it is a concentrated ride on
whatever is hottest (AppLovin, Palantir, Carvana, Robinhood, Nvidia), with brutal years when the leaders turn
(2021-23), and it lost to SPY once the ten biggest winners are removed. A fair next step is a free forward
shadow sleeve, not money.
