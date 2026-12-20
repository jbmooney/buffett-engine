# "Buy at the price" watchlist: steady businesses bought at the low end of a value range

Point-in-time from Sharadar annual (ARY) data, each fact used only after its filing date (datekey).

Steady business, judged each month from the last 5 fiscal years filed (at least 4 needed):
  revenue never down more than 10% in a year; positive net income every year; operating margin's standard
  deviation under 5 points; not Financial Services, Real Estate, Technology or airlines (Jonathan's exclusions
  plus businesses whose earnings do not measure owner cash). At least $250k/day traded.
Value range (whole company): normalised owner earnings = median over those years of
  net income + depreciation - capital spending (all capex, so conservative), plus net cash (cash and short-term
  investments minus debt) from the latest year:
  low = OE / 10% + net cash, middle = OE / 8% + net cash, high = OE / 6% + net cash.
Buy at the first month-end close where market cap <= low value (no position held). Sell at the first month-end
  where market cap >= the entry's middle value, or after 36 months, or at the end of the data (marked to market).
  Delisted names settle at the deal price or half the last trade. Costs by liquidity tier, round trip.
Why it got cheap: "with the market" if the stock's 3-month return was no more than 15 points worse than SPY's,
  else "company-specific".

Sharadar's 10-year history starts with fiscal 2016, so 4 years of history exist only from early 2020: buys are
tested from Jan 2020 (one bear-market spring) to Nov 2025. Thresholds were fixed before the run and not tuned,
so there is no separate train period; years are reported separately.

  python run_value_watchlist.py   # writes results/value_watchlist.md and value_watchlist_trades.csv


Steady businesses passing the test at a month-end: median 441, range 184-674 (of ~8851 non-excluded common stocks in the data).

| Group | Trades | Mean return | Median | SPY same days | Mean vs SPY | Beat SPY | Lost >30% | Mean without best 5 |
|---|---|---|---|---|---|---|---|---|
| All | 155 | +45.5% | +32.9% | +31.1% | +14.4% | 59% | 13% | +33.1% |
| with the market | 54 | +27.4% | +31.9% | +29.0% | -1.6% | 57% | 13% | +17.6% |
| company-specific | 101 | +55.1% | +37.5% | +32.2% | +22.9% | 60% | 13% | +36.3% |
| Bought in 2020 | 59 | +97.0% | +62.5% | +38.4% | +58.6% | 71% | 3% | +67.4% |
| Bought in 2021 | 4 | +10.6% | +6.3% | +26.9% | -16.3% | 50% | 25% | +nan% |
| Bought in 2022 | 17 | -9.2% | -11.4% | +39.6% | -48.8% | 35% | 35% | -33.6% |
| Bought in 2023 | 18 | +38.7% | +35.7% | +56.8% | -18.0% | 56% | 6% | +14.1% |
| Bought in 2024 | 12 | +18.6% | +31.2% | +27.2% | -8.6% | 58% | 17% | -10.7% |
| Bought in 2025 | 20 | +14.6% | +13.1% | +16.9% | -2.3% | 55% | 20% | -5.6% |
| Bought in 2026 | 25 | +9.2% | +5.3% | +3.5% | +5.7% | 56% | 16% | -5.4% |
| Exit: reached value | 74 | +91.1% | +59.3% | +27.6% | +63.6% | 95% | 0% | +67.6% |
| Exit: 36 months | 36 | +15.8% | +3.3% | +57.3% | -41.5% | 17% | 22% | -10.7% |
| Exit: delisted | 7 | -9.1% | -3.7% | +37.0% | -46.1% | 29% | 43% | -77.8% |
| Exit: still open | 38 | -5.2% | -7.6% | +12.0% | -17.3% | 37% | 24% | -14.2% |

Average holding: 1.4 years. Typical buys (largest by market cap at entry):

| Bought | Ticker | Why cheap | Return | SPY | Exit |
|---|---|---|---|---|---|
| 2025-07 | ELV | company-specific | +40% | +21% | reached value 2026-05 |
| 2025-01 | GM | with the market | +71% | +22% | still open 2026-12 |
| 2020-10 | BIIB | with the market | +36% | +33% | reached value 2021-06 |
| 2024-10 | HUM | company-specific | +57% | +34% | reached value 2026-06 |
| 2024-12 | ADM | company-specific | +37% | +19% | reached value 2026-01 |
| 2020-03 | VLO | company-specific | +81% | +49% | reached value 2021-02 |
| 2023-05 | TSN | company-specific | +24% | +86% | 36 months 2026-06 |
| 2022-06 | BBY | with the market | +31% | +9% | reached value 2022-11 |
| 2025-07 | CNC | company-specific | +105% | +15% | reached value 2026-04 |
| 2026-06 | LULU | company-specific | -20% | -3% | still open 2026-12 |
| 2022-10 | SKYD | company-specific | -11% | +84% | 36 months 2025-10 |
| 2022-09 | IP | company-specific | +59% | +58% | reached value 2024-07 |
| 2020-09 | OMC | company-specific | +39% | +14% | reached value 2021-02 |
| 2025-07 | MOH | company-specific | +38% | +15% | still open 2026-12 |
| 2026-06 | DDS | company-specific | +26% | +2% | reached value 2026-09 |
| 2023-03 | WSM | with the market | +56% | +12% | reached value 2023-11 |
| 2026-10 | CTVA | with the market | -33% | -5% | still open 2026-12 |
| 2020-03 | VTRS | with the market | -7% | +56% | reached value 2021-03 |
| 2024-08 | AGCO | company-specific | +30% | +14% | reached value 2025-07 |
| 2020-02 | LEA | with the market | +62% | +37% | reached value 2021-03 |
| 2020-03 | TXT | company-specific | +68% | +42% | reached value 2020-11 |
| 2025-11 | HRB | company-specific | +16% | +6% | still open 2026-12 |
| 2020-01 | HRB | with the market | +120% | +28% | reached value 2022-08 |
| 2020-02 | MAN | with the market | +63% | +44% | reached value 2021-04 |
| 2023-05 | NXST | company-specific | +32% | +86% | 36 months 2026-06 |

Worst 10:

| Bought | Ticker | Why cheap | Return | SPY | Exit |
|---|---|---|---|---|---|
| 2022-03 | BIGGQ | company-specific | -100% | +32% | delisted 2024-09 |
| 2025-01 | SSTK | with the market | -90% | +22% | still open 2026-12 |
| 2023-04 | MED | company-specific | -89% | +80% | 36 months 2026-04 |
| 2022-03 | VRA | with the market | -73% | +29% | 36 months 2025-03 |
| 2022-03 | ZUMZ | company-specific | -62% | +29% | 36 months 2025-03 |
| 2022-09 | NUS | company-specific | -60% | +94% | 36 months 2025-09 |
| 2026-01 | LOVE | with the market | -60% | +5% | still open 2026-12 |
| 2020-01 | CULP | company-specific | -59% | +33% | 36 months 2023-01 |
| 2024-01 | MBUU | company-specific | -55% | +54% | still open 2026-12 |
| 2025-02 | TTSH | with the market | -55% | +16% | delisted 2025-12 |

## Reading

Without the 2020 buys (the COVID crash, 59 trades): 96 buys from 2021 on, mean +13.8% vs SPY +26.6% over the same days
(-12.8 points), median +17.9%, 52% beat SPY, 19% lost more than 30%. Company-specific falls -15.4 points vs SPY,
falls with the market -8.0. The whole-period gain comes from one panic (2020: +58.6 points vs SPY).
When a buy reached its value it made +91% on average; a third never did, and those trailed SPY badly.
