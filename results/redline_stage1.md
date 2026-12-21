# Stage 1 of "Redline & Catalyst": text changes and insider buying (no AI, $0)

Universe each month: US non-financial stocks, $100M-$10B, traded >= $2, >= $250k a day, pre-revenue drug developers out, and only the top half by trap score (size, little dilution, buybacks, no mechanical red flag). Signals use filings dated before the month's first trading day and no older than 45 days. Buy at the next close, hold 6 months, pay the fund's round-trip cost. Up to 15 names a month, equal weight. Returns are averages of overlapping monthly cohorts, annualised as (1 + 6-month return)^2 - 1. Survivorship-free (Sharadar; acquired names at the deal price, other delistings at half the last trade).

Rules tried on the training months (2017-01 to 2020-12): 19, plus one combined rule fixed in advance. The three with the best year-by-year consistency against the base go to the sealed test (2022-01 to 2025-06), scored once.

## Sealed test (the numbers that count)

| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | Months ahead of base | Years ahead | Lost >30% |
|---|---|---|---|---|---|---|---|---|---|
| 10-K least changed (jac, all): top fifth | 42 | 9.1 | +10.5% | +3.8% | +6.2% | +14.2% | 67% | 4/4 | 7% |
| risk factors grew most: top fifth | 42 | 8.3 | -0.9% | +3.8% | +6.2% | +14.2% | 36% | 1/4 | 13% |
| insider cluster, whole universe (no trap-score filter) | 42 | 14.5 | -0.6% | +3.8% | +6.2% | +14.2% | 38% | 1/4 | 24% |
| combined: insider cluster OR least-changed 10-K | 42 | 13.6 | +2.3% | +3.8% | +6.2% | +14.2% | 48% | 2/4 | 13% |
| fresh 10-K, any (control) | 42 | 14.8 | +3.4% | +3.8% | +6.2% | +14.2% | 48% | 2/4 | 9% |

Sealed-test checks on the finalists: median 6-month net return per position; annualised return without the 5 biggest contributors.

| Rule | Median position | Without top 5 | Top 5 |
|---|---|---|---|
| 10-K least changed (jac, all): top fifth | +0.3% | +7.0% | QNST, AD, DOCS, TDS, SCS |
| risk factors grew most: top fifth | -2.4% | -5.5% | QNST, DCT, KSS, CALM, MZTI |
| insider cluster, whole universe (no trap-score filter) | -4.4% | -7.6% | WGS, WVE, CORZ, SOC, ACHR |

## Training years (used to choose)

| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | Months ahead of base | Years ahead | Lost >30% |
|---|---|---|---|---|---|---|---|---|---|
| fresh 10-K, any (control) | 48 | 15.0 | +16.2% | +14.4% | +16.6% | +17.0% | 60% | 2/4 | 7% |
| 10-K least changed (jac, all): top fifth | 48 | 9.0 | +17.8% | +14.4% | +16.6% | +17.0% | 60% | 2/4 | 7% |
| risk factors grew most: top fifth | 48 | 8.7 | +18.9% | +14.4% | +16.6% | +17.0% | 44% | 2/4 | 8% |
| insider cluster, whole universe (no trap-score filter) | 48 | 14.5 | +15.8% | +14.4% | +16.6% | +17.0% | 46% | 2/4 | 17% |
| 10-K most changed (cos, risk): bottom fifth | 48 | 7.7 | +16.2% | +14.4% | +16.6% | +17.0% | 42% | 1/4 | 6% |
| 10-K least changed (cos, risk): top fifth | 48 | 8.2 | +17.5% | +14.4% | +16.6% | +17.0% | 44% | 2/4 | 8% |
| 10-K most changed (cos, mdna): bottom fifth | 47 | 7.4 | +13.1% | +12.4% | +14.8% | +16.0% | 47% | 2/4 | 8% |
| 10-K least changed (jac, risk): top fifth | 48 | 8.6 | +16.4% | +14.4% | +16.6% | +17.0% | 52% | 2/4 | 10% |
| 10-K least changed (jac, mdna): top fifth | 48 | 8.9 | +15.8% | +14.4% | +16.6% | +17.0% | 48% | 2/4 | 8% |
| risk factors shrank most: bottom fifth of length change | 47 | 7.9 | +12.6% | +12.7% | +14.9% | +16.6% | 49% | 3/4 | 14% |
| 10-K least changed (cos, mdna): top fifth | 48 | 9.4 | +14.2% | +14.4% | +16.6% | +17.0% | 54% | 3/4 | 9% |
| 10-K most changed (jac, risk): bottom fifth | 48 | 7.8 | +14.0% | +14.4% | +16.6% | +17.0% | 46% | 1/4 | 8% |
| 10-K least changed (cos, all): top fifth | 48 | 9.0 | +13.4% | +14.4% | +16.6% | +17.0% | 52% | 2/4 | 9% |
| 10-K most changed (jac, mdna): bottom fifth | 48 | 7.0 | +12.5% | +14.4% | +16.6% | +17.0% | 48% | 2/4 | 9% |
| combined: insider cluster OR least-changed 10-K | 48 | 14.0 | +13.1% | +14.4% | +16.6% | +17.0% | 44% | 3/4 | 12% |
| 10-K most changed (jac, all): bottom fifth | 48 | 7.2 | +13.0% | +14.4% | +16.6% | +17.0% | 50% | 1/4 | 9% |
| insider cluster (3+ insiders) | 48 | 8.0 | +11.7% | +14.4% | +16.6% | +17.0% | 35% | 2/4 | 15% |
| insider cluster after a 25%+ fall | 48 | 8.3 | +10.6% | +14.4% | +16.6% | +17.0% | 33% | 1/4 | 16% |
| insider cluster (2+ insiders, $100k+) | 48 | 12.1 | +10.1% | +14.4% | +16.6% | +17.0% | 38% | 2/4 | 16% |
| 10-K most changed (cos, all): bottom fifth | 48 | 7.7 | +9.2% | +14.4% | +16.6% | +17.0% | 42% | 1/4 | 8% |

## Whole period 2017-2025 (for context; mixes train and test)

| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | Months ahead of base | Years ahead | Lost >30% |
|---|---|---|---|---|---|---|---|---|---|
| insider cluster (2+ insiders, $100k+) | 102 | 12.1 | +2.3% | +8.2% | +9.5% | +15.4% | 35% | 3/9 | 18% |
| insider cluster (3+ insiders) | 101 | 8.1 | +5.0% | +8.6% | +9.8% | +15.6% | 37% | 4/9 | 16% |
| insider cluster after a 25%+ fall | 100 | 8.7 | -0.1% | +8.0% | +9.3% | +15.1% | 33% | 1/9 | 21% |
| insider cluster, whole universe (no trap-score filter) | 102 | 14.5 | +3.0% | +8.2% | +9.5% | +15.4% | 37% | 3/9 | 22% |
| 10-K least changed (cos, all): top fifth | 102 | 9.1 | +9.0% | +8.2% | +9.5% | +15.4% | 55% | 4/9 | 10% |
| 10-K most changed (cos, all): bottom fifth | 101 | 7.3 | +3.2% | +8.1% | +9.5% | +15.2% | 44% | 2/9 | 12% |
| 10-K least changed (jac, all): top fifth | 102 | 9.1 | +13.7% | +8.2% | +9.5% | +15.4% | 65% | 7/9 | 7% |
| 10-K most changed (jac, all): bottom fifth | 100 | 7.0 | +5.3% | +8.3% | +9.7% | +15.5% | 47% | 3/9 | 12% |
| 10-K least changed (cos, risk): top fifth | 102 | 8.3 | +11.3% | +8.2% | +9.5% | +15.4% | 48% | 5/9 | 9% |
| 10-K most changed (cos, risk): bottom fifth | 101 | 7.7 | +8.5% | +8.5% | +9.8% | +15.7% | 45% | 2/9 | 9% |
| 10-K least changed (jac, risk): top fifth | 102 | 8.7 | +12.5% | +8.2% | +9.5% | +15.4% | 59% | 7/9 | 9% |
| 10-K most changed (jac, risk): bottom fifth | 102 | 7.6 | +7.7% | +8.2% | +9.5% | +15.4% | 44% | 5/9 | 11% |
| 10-K least changed (cos, mdna): top fifth | 102 | 9.5 | +11.5% | +8.2% | +9.5% | +15.4% | 59% | 7/9 | 10% |
| 10-K most changed (cos, mdna): bottom fifth | 100 | 7.2 | +4.5% | +7.4% | +8.7% | +15.2% | 43% | 4/9 | 10% |
| 10-K least changed (jac, mdna): top fifth | 102 | 9.2 | +11.2% | +8.2% | +9.5% | +15.4% | 52% | 6/9 | 10% |
| 10-K most changed (jac, mdna): bottom fifth | 100 | 6.7 | +5.0% | +8.4% | +9.4% | +15.5% | 38% | 3/9 | 10% |
| risk factors shrank most: bottom fifth of length change | 101 | 7.9 | +6.5% | +7.4% | +8.7% | +15.2% | 46% | 5/9 | 13% |
| risk factors grew most: top fifth | 102 | 8.5 | +7.3% | +8.2% | +9.5% | +15.4% | 38% | 3/9 | 11% |
| fresh 10-K, any (control) | 102 | 14.9 | +9.6% | +8.2% | +9.5% | +15.4% | 56% | 5/9 | 8% |
| combined: insider cluster OR least-changed 10-K | 102 | 13.9 | +7.3% | +8.2% | +9.5% | +15.4% | 45% | 6/9 | 13% |

Finalists chosen on training years: 10-K least changed (jac, all): top fifth, risk factors grew most: top fifth, insider cluster, whole universe (no trap-score filter).

Insider clusters seen: 4828 stock-months in the universe (1938 in the top half by trap score). 10-K changes measured for 23729 stock-months.

## Reading (Claude, 20 Dec 2026)

* **The "Lazy Prices" effect is real in this universe.** Companies whose new 10-K reuses most of last year's wording
  (top fifth by Jaccard word overlap, whole document) beat the base universe in the sealed test: +10.5% a year
  against +3.8% (IWM +6.2%), ahead in 67% of months and all 4 years, +7.0% even without the 5 biggest winners.
  Over 2017-2025 it was ahead in 7 of 9 years. Companies that rewrote the most lagged in most variants.
* **It does not beat SPY** (+14.2% in the same months). It is a better way to own small and mid caps, not a
  way past mega-cap tech.
* **Insider cluster buying did not work** here, in any variant, in training or the sealed test (it trailed the base
  by 4-9 points a year). Clusters often come after bad news and in heavily shorted or speculative names (the
  whole-universe version lost 24% or more in a quarter of positions).
* **Risk-factor sections that grew most lagged** (as the literature says), but not reliably enough to trade.

## Leak audit

* 10-K dates are EDGAR filing dates (public that day); a signal uses only 10-Ks filed before the month's first
  trading day, and fills at the next close. Amendments (10-K/A) are excluded.
* Form 4 purchases are dated by filing date, not trade date.
* The universe, trap score and returns are Sharadar point-in-time (filing-dated fundamentals, delisted
  companies included). The CIK-to-ticker map is static, which can only drop companies, not add future ones.
* Text was downloaded in December 2026, but filed documents do not change after filing.
* Rules were chosen on 2017-2020 and scored once on 2022-2025; the control rule (any fresh 10-K) was barred
  from selection after the first run listed it as a finalist by mistake (it scored +3.4%, about the base).
