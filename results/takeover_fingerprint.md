# Takeover fingerprint: can past targets' numbers flag the next ones?

Universe each month-end: US common stocks, $100M-$10B market cap (Sharadar DAILY), at least $250k a day
traded, price >= $1. Label: the stock becomes a takeover target (merger vote, tender offer, going private or
written-consent merger in results/deals_backtest_takeovers.csv, dated by the announcement 8-K in
results/deals_announcement.csv where found, else by the deal filing) within the next 12 months.
Features, all known at the month-end (latest trailing-twelve-month SF1 row filed before it, prices up to it):
log market cap, book/price, EBITDA/EV, free cash flow/EV, revenue growth over a year, gross margin, return on
assets, debt/assets, cash/market cap, R&D/revenue, change in share count over a year, 12-month and 1-month
price return, distance below the 52-week high, 6-month volatility, and the sector.
Model: L2-regularised logistic regression (scikit-learn, C=0.1, features ranked to percentiles within each
month so it compares like with like). Trained once on month-ends 2017-01 to 2019-12 (labels end Dec 2020).
Sealed test: month-ends 2021-01 to 2024-12 (labels end Dec 2025, the end of the deals list), and 2025 for
returns only. Each month buy the top 30 by score, equal weight, hold 12 months; delisted names settle at the
last trade if acquired, else half of it; round trip 1% (>= $1M a day), 3% below. Compared with IWM and with
the whole universe equal-weighted over the same 12 months (the second removes the small-cap effect). No
setting was tuned on the test years.
  python run_takeover.py   # writes results/takeover_fingerprint.md and takeover_fingerprint_picks.csv


Rows: 301,917 stock-months, 14,458 of them a target within 12 months (base rate 5.1%).

## Does the model find targets?

Ranking quality (AUC, 0.5 = coin toss): training years 0.62, sealed 0.57.

| Period | Top-30 hit rate (target within 12 months) | Base rate | Lift |
|---|---|---|---|
| Train 2017-19 | 14.4% | 5.5% | 2.6x |
| Gap 2020 | 14.2% | 5.8% | 2.4x |
| Sealed 2021-24 | 8.5% | 4.6% | 1.8x |

## Returns (12 months after each month's buy, net of costs)

| Period | Monthly cohorts | Top 30 mean | Top 30 median stock | Without best 5 stocks | Universe (equal wt) | IWM | Top 30 vs IWM | Cohorts beating IWM | Years ahead of IWM |
|---|---|---|---|---|---|---|---|---|---|
| Train 2017-19 | 36 | -4.7% | -2.1% | -6.2% | +1.5% | +3.7% | -8.4% | 22% | 0 of 3 |
| Gap 2020 | 12 | +85.6% | +40.8% | +68.0% | +57.5% | +52.0% | +33.6% | 67% | 1 of 1 |
| Sealed 2021-25 | 59 | -3.9% | -6.2% | -6.8% | +3.5% | +7.0% | -10.9% | 17% | 2 of 5 |

By sealed year:

| Buy year | Top 30 | Universe | IWM | Hit rate |
|---|---|---|---|---|
| 2021 | -12.6% | -17.6% | -15.0% | 13.1% |
| 2022 | -14.4% | -5.9% | +0.6% | 5.6% |
| 2023 | +4.5% | +11.4% | +17.6% | 6.1% |
| 2024 | +10.1% | +6.7% | +6.5% | 9.2% |
| 2025 | -7.6% | +24.6% | +26.9% | n/a |

## What the model learned (weights on percentile ranks; positive = more likely a target)

| Feature | Weight |
|---|---|
| roa | -0.87 |
| ret12 | -0.78 |
| sec_Real Estate | -0.51 |
| sec_Financial Services | -0.46 |
| sec_Industrials | -0.44 |
| log_mcap | -0.44 |
| sec_None | +0.26 |
| sec_Technology | +0.26 |
| sec_Energy | +0.29 |
| off_high | +0.34 |
| fcf_ev | +0.42 |
| gross_margin | +0.47 |

Sealed picks by sector: Technology 76%, Energy 16%, Utilities 5%, Communication Services 2%.
