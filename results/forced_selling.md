# Forced and mechanical selling: does the stock bounce afterwards?

Three events, all point-in-time from Sharadar (2016-06 on):
  a1 dividend cut to zero: a stock that paid at least 4 dividends in the prior 2 years misses its next one.
     The event date is the last dividend + 1.5 x the median gap between its recent dividends (the day an
     income fund would know the dividend has stopped); a dividend paid before that day cancels the event.
  a2 falls below $5: first close under $5 (unadjusted) after at least 250 trading days at or above $5.
     Many institutions may not hold or buy sub-$5 stocks. One event per stock per 12 months.
  a3 index-deletion proxy: each 31 May, all US common stocks are ranked by market cap (Russell's rank day).
     "Out of the 3000": ranked 1001-3000 a year earlier, now below 3000 (Russell 2000 deletion).
     "Down to small cap": ranked 1-1000 a year earlier, now 1001-3000 (Russell 1000 -> 2000 move; index
     funds tracking the 1000 sell, those tracking the 2000 buy, so the net effect is ambiguous).
     Event date = 30 June (reconstitution day).
For each event: buy at the close 1 month and 3 months after it, hold 12 months; delisted names settle at
the deal price or half the last trade; round trip 1% (>= $1M/day traded), 3% (>= $250k/day) or 6% below
(the tiny-stock cost tiers); vs IWM over the same 12 months. Event years 2017-2020 = training, 2021-2025 =
sealed (no rule was tuned: the definitions above were written before the run).
"Better half" = the top half of each event group by the trap score (bigger, little dilution over 2 years,
buybacks; run_partnership.trap_score without the code flags), ranked within the event type and year.
  python run_forced_selling.py   # writes results/forced_selling.md and forced_selling_events.csv


Returns are 12 months after buying, net of costs. "Years ahead" = event years in which the group's mean beat IWM's.

| Event, buy lag, period | Buys | Mean | Median | IWM same days | Mean vs IWM | Lost >30% | Mean without best 5 | Years ahead |
|---|---|---|---|---|---|---|---|---|
| a1 dividend stopped, +1m, 2017-20 | 287 | +56.4% | +39.1% | +32.2% | +24.1% | 13% | +46.7% | 2 of 4 |
| &nbsp;&nbsp;better half by trap score | 144 | +51.1% | +42.2% | +31.1% | +19.9% | 9% | +44.5% | 3 of 4 |
| a1 dividend stopped, +1m, 2021-25 sealed | 118 | -3.0% | -8.1% | +10.7% | -13.7% | 31% | -14.1% | 2 of 5 |
| &nbsp;&nbsp;better half by trap score | 60 | +0.9% | -1.0% | +10.6% | -9.7% | 25% | -13.2% | 2 of 5 |
| a1 dividend stopped, +3m, 2017-20 | 280 | +58.5% | +38.0% | +29.9% | +28.6% | 13% | +47.9% | 2 of 4 |
| &nbsp;&nbsp;better half by trap score | 141 | +47.6% | +38.3% | +29.9% | +17.7% | 9% | +37.7% | 3 of 4 |
| a1 dividend stopped, +3m, 2021-25 sealed | 106 | +3.3% | -1.7% | +12.2% | -9.0% | 23% | -7.9% | 1 of 5 |
| &nbsp;&nbsp;better half by trap score | 56 | -4.0% | +1.3% | +12.2% | -16.1% | 25% | -14.4% | 1 of 5 |
| a2 fell below $5, +1m, 2017-20 | 838 | +62.6% | +27.5% | +40.0% | +22.6% | 27% | +56.6% | 1 of 4 |
| &nbsp;&nbsp;better half by trap score | 420 | +68.4% | +43.5% | +39.8% | +28.5% | 25% | +61.0% | 2 of 4 |
| a2 fell below $5, +1m, 2021-25 sealed | 1283 | -9.8% | -33.7% | +8.0% | -17.8% | 53% | -12.4% | 0 of 5 |
| &nbsp;&nbsp;better half by trap score | 643 | -1.6% | -17.1% | +8.4% | -10.0% | 44% | -5.7% | 1 of 5 |
| a2 fell below $5, +3m, 2017-20 | 830 | +42.1% | +20.5% | +29.2% | +12.8% | 29% | +37.3% | 2 of 4 |
| &nbsp;&nbsp;better half by trap score | 416 | +43.6% | +26.9% | +28.5% | +15.1% | 25% | +36.7% | 2 of 4 |
| a2 fell below $5, +3m, 2021-25 sealed | 1252 | -11.6% | -31.7% | +8.6% | -20.2% | 51% | -14.5% | 0 of 5 |
| &nbsp;&nbsp;better half by trap score | 627 | -3.4% | -19.8% | +8.9% | -12.3% | 43% | -8.1% | 0 of 5 |
| a3 down to small cap, +1m, 2017-20 | 305 | +22.3% | +13.3% | +18.4% | +3.9% | 18% | +18.4% | 1 of 4 |
| &nbsp;&nbsp;better half by trap score | 154 | +23.8% | +16.7% | +18.4% | +5.4% | 16% | +19.1% | 2 of 4 |
| a3 down to small cap, +1m, 2021-25 sealed | 431 | +0.4% | -2.3% | +5.7% | -5.3% | 23% | -2.2% | 2 of 5 |
| &nbsp;&nbsp;better half by trap score | 217 | +6.7% | +1.7% | +5.8% | +1.0% | 12% | +4.1% | 2 of 5 |
| a3 down to small cap, +3m, 2017-20 | 304 | +26.5% | +14.1% | +15.5% | +11.0% | 18% | +21.7% | 2 of 4 |
| &nbsp;&nbsp;better half by trap score | 153 | +24.6% | +17.3% | +15.6% | +9.0% | 16% | +19.4% | 2 of 4 |
| a3 down to small cap, +3m, 2021-25 sealed | 429 | +1.4% | -4.0% | +4.3% | -2.8% | 25% | -1.9% | 1 of 5 |
| &nbsp;&nbsp;better half by trap score | 216 | +6.5% | +1.2% | +4.2% | +2.3% | 19% | +2.5% | 3 of 5 |
| a3 out of the 3000, +1m, 2017-20 | 524 | +34.7% | -3.8% | +18.0% | +16.8% | 38% | +21.6% | 3 of 4 |
| &nbsp;&nbsp;better half by trap score | 263 | +22.2% | +4.4% | +17.9% | +4.3% | 32% | +12.5% | 2 of 4 |
| a3 out of the 3000, +1m, 2021-25 sealed | 1026 | -5.7% | -25.5% | +4.5% | -10.2% | 47% | -9.6% | 1 of 5 |
| &nbsp;&nbsp;better half by trap score | 515 | +3.1% | -9.3% | +4.5% | -1.4% | 32% | -2.3% | 2 of 5 |
| a3 out of the 3000, +3m, 2017-20 | 516 | +26.4% | -10.0% | +15.3% | +11.2% | 39% | +15.2% | 3 of 4 |
| &nbsp;&nbsp;better half by trap score | 259 | +22.2% | -8.3% | +15.2% | +7.0% | 35% | +10.3% | 1 of 4 |
| a3 out of the 3000, +3m, 2021-25 sealed | 1003 | -9.5% | -29.6% | +2.0% | -11.5% | 50% | -14.2% | 1 of 5 |
| &nbsp;&nbsp;better half by trap score | 503 | -1.9% | -12.8% | +2.0% | -3.9% | 37% | -6.3% | 1 of 5 |

Events found: a2 fell below $5 2362, a3 out of the 3000 1576, a1 dividend stopped 828, a3 down to small cap 741.

## Reading

No edge. Every event type looked good in the 2017-20 training years, but those years are dominated by buys
that rode the 2020 crash and rebound (IWM itself averaged +15% to +40% over the same windows). On the sealed
2021-25 years every event type trailed IWM, at both buy lags: dividend stopped -9 to -14 points, fell below
$5 -18 to -20 (half lost more than 30%), dropped out of the top 3000 -10 to -12, moved down to small cap
-3 to -5. Keeping the better half by trap score cut the losses (and the share losing >30%) but only the
"down to small cap" group got to about IWM (+1 to +2 points, 2-3 of 5 years). Not shadowed.
