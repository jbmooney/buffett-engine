# Announcement-day merger arbitrage (2016-2025, no AI)

Of 2163 takeover targets from the earlier deals test, 2067 had their own 8-K with item 1.01 (merger agreement) in the 150 days before the first deal document, and 2067 could be priced and closed out. Entry at the first close after that 8-K's filing date; offer price from the deal document; held to payout (delisting) or 18 months; fund trading costs both ways; failed delistings at half the last trade. Median lead over the old entry: 42 days. Median spread at announcement entry +0.9% vs +0.6% at the old (later) entry, for cash deals.

## Choosing the rule on deals announced 2016-2020

| Group | Deals | Median net | Mean net | Median days held | Median annualised | Mean vs T-bills | Mean vs IWM | Lost >20% |
|---|---|---|---|---|---|---|---|---|
| cash deals, spread 0% to 25% | 360 | -0.4% | -1.9% | 94 | -1.7% | -2.3% | -5.6% | 4% |
| cash deals, spread 0% to 25%, small (<$5M a day) | 119 | -1.8% | -4.6% | 87 | -9.6% | -5.9% | -9.9% | 8% |
| cash deals, spread 0% to 60% | 364 | -0.5% | -2.0% | 94 | -1.7% | -2.5% | -5.9% | 5% |
| cash deals, spread 0% to 60%, small (<$5M a day) | 122 | -1.8% | -5.2% | 87 | -9.7% | -6.6% | -10.4% | 8% |
| cash deals, spread 3% to 25% | 77 | +2.1% | -2.2% | 166 | +4.7% | -3.4% | -7.2% | 13% |
| cash deals, spread 3% to 25%, small (<$5M a day) | 30 | +1.7% | -4.2% | 140 | +3.9% | -7.5% | -10.9% | 17% |
| cash deals, spread 3% to 60% | 81 | +2.0% | -2.9% | 174 | +4.6% | -4.6% | -8.1% | 14% |
| cash deals, spread 3% to 60%, small (<$5M a day) | 33 | +1.2% | -6.4% | 142 | +3.1% | -9.7% | -12.5% | 18% |
| cash deals, spread 5% to 25% | 39 | +4.1% | +0.6% | 166 | +6.7% | +0.3% | -5.4% | 13% |
| cash deals, spread 5% to 25%, small (<$5M a day) | 15 | +2.8% | +0.7% | 142 | +7.5% | -4.1% | -6.7% | 13% |
| cash deals, spread 5% to 60% | 43 | +2.8% | -0.9% | 178 | +6.5% | -2.3% | -7.3% | 14% |
| cash deals, spread 5% to 60%, small (<$5M a day) | 18 | +2.3% | -4.2% | 152 | +6.7% | -8.9% | -10.4% | 17% |
| cash deals, spread 8% to 25% | 20 | +6.9% | +0.6% | 188 | +7.1% | -1.0% | -14.8% | 15% |
| cash deals, spread 8% to 25%, small (<$5M a day) | 9 | +5.1% | -0.3% | 161 | +16.0% | -7.4% | -13.2% | 22% |
| cash deals, spread 8% to 60% | 24 | +3.4% | -2.0% | 224 | +5.5% | -5.8% | -16.8% | 17% |
| cash deals, spread 8% to 60%, small (<$5M a day) | 12 | +0.5% | -7.3% | 170 | +1.8% | -13.5% | -16.9% | 25% |
| cash deals, spread 12% to 25% | 9 | -0.8% | -11.0% | 197 | -2.9% | -17.0% | -20.2% | 33% |
| cash deals, spread 12% to 25%, small (<$5M a day) | 6 | +3.9% | -9.7% | 170 | +9.0% | -22.5% | -26.9% | 33% |
| cash deals, spread 12% to 60% | 13 | -1.5% | -12.3% | 252 | -2.9% | -20.8% | -22.2% | 31% |
| cash deals, spread 12% to 60%, small (<$5M a day) | 9 | -1.5% | -16.0% | 178 | -2.9% | -25.1% | -26.8% | 33% |
| every target (no rule) | 1067 | -0.8% | -1.5% | 128 | -3.4% | -4.6% | -10.5% | 16% |

Chosen on 2016-2020 (best mean excess over T-bills, at least 40 deals): **cash deals, spread 0% to 25%**.

## Sealed test: deals announced 2021-2025, scored once

| Group | Deals | Median net | Mean net | Median days held | Median annualised | Mean vs T-bills | Mean vs IWM | Lost >20% |
|---|---|---|---|---|---|---|---|---|
| cash deals, spread 0% to 25% (chosen) | 405 | +0.7% | -0.4% | 96 | +2.2% | -1.6% | -2.1% | 3% |
| every target (no rule) | 1000 | -0.0% | -5.8% | 119 | -0.0% | -7.6% | -8.5% | 18% |

## Robustness

| Period | Deals | Mean net | Mean without the 5 best | Median | Share that lost money | Worst |
|---|---|---|---|---|---|---|
| 2016-2020 (train) | 360 | -1.9% | -2.7% | -0.4% | 60% | -99% (SMRTQ) |
| 2021-2025 (test) | 405 | -0.4% | -0.6% | +0.7% | 32% | -99% (MVLA) |

By year announced (chosen rule):

| Year | Deals | Mean net | Mean vs T-bills | Lost >20% |
|---|---|---|---|---|
| 2016 | 80 | -1.9% | +1.5% | 2% |
| 2017 | 80 | -1.7% | -2.1% | 4% |
| 2018 | 90 | -1.2% | -1.9% | 3% |
| 2019 | 73 | -1.7% | -2.3% | 5% |
| 2020 | 37 | -4.6% | -4.6% | 11% |
| 2021 | 76 | -1.3% | -1.4% | 4% |
| 2022 | 98 | -1.7% | -2.8% | 5% |
| 2023 | 69 | +0.5% | -1.3% | 1% |
| 2024 | 82 | -0.1% | -2.3% | 4% |
| 2025 | 80 | +1.2% | +0.1% | 0% |

## Leak audit and biases

- Entry uses only the 8-K's filing date (public by that day's close at the latest); the fill is the next close.
- The offer price comes from the later deal document. If the bid was raised in between, that later price overstates the spread seen on announcement day: it can change which deals pass the spread rule (a small look-ahead), though not the returns, which come from market prices.
- Survivorship: deals that broke before a definitive proxy or 14D-9 are missing. If 3% of announced deals broke that early and each lost 30%, the true mean per deal is about 1 point lower than shown.
- Rule chosen on 2016-2020 only; the 2021-2025 rows were computed once, after the choice.

