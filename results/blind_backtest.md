# Blinded backtest of the small-cap deep read

Each June the reader saw blinded 10-Ks (no name, ticker or calendar years) for a random sample of up to 250 small caps, deep-read the top 25, and picked up to 10 'buys' (empty slots held as cash). Returns: the next 12 months, dividends included.

| Year | Picks | Picks return | All sampled small caps | IWM |
|---|---|---|---|---|
| 2015 |  | +0.0% | -10.7% | -6.6% |
| 2016 |  | +0.0% | +26.7% | +24.4% |
| 2017 |  | +0.0% | +27.8% | +17.7% |
| 2018 | LGL | +5.8% | +9.9% | -3.5% |
| 2019 |  | +0.0% | +11.2% | -6.6% |
| 2020 | LGL | +2.2% | +90.7% | +61.9% |
| 2021 | LGL | +2.5% | -39.1% | -25.4% |
| 2022 |  | +0.0% | -0.2% | +12.4% |

Compound per year: picks +1.3%, all sampled +9.4%, IWM +6.7%.

API cost about $33.32.

Hindsight can only flatter these picks, so treat a win as encouraging and a loss as decisive.

## Looser reading (computed afterwards from blind_backtest_reads.csv, no extra API cost)

The strict buy rule fired only 3 times in 8 years (all one company, LGL), so the portfolio sat in cash.
Ranking instead by the deep read's own order (buy/watch, then conviction, then upside), top 10 each year:

| Group (June-to-June, 2015-2022) | Compound per year |
|---|---|
| Top 10 buy/watch from the deep read | +22.4% |
| All 25 deep-read names (the triage's top 10%) | +17.3% |
| Deep-read names rated "avoid" | +16.1% |
| All 250 sampled small caps | +9.4% |
| IWM | +6.7% |

Cautions: the sample only includes companies Yahoo can still price (survivors), which is why even "all sampled"
beats IWM; blinding cannot remove everything the model may remember; 25 names a year is a small sample. Most of
the gap comes from the cheap first-pass ranking, not from the final buy/avoid verdict. The forward paper
portfolio is the real test.
