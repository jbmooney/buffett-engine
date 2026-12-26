# Intangible-adjusted value: is "cheap" better once R&D and brand count as assets?

Plain book value treats a company's R&D and much of its selling and admin spending as expenses that vanish,
so knowledge-heavy firms look dear and old-economy firms look cheap. The fix tried here is the common one in
the literature (Peters-Taylor, Arnott et al. 2021, Eisfeldt-Kim-Papanikolaou): add an estimate of the
intangible capital that spending built. The rule was fixed before any return was looked at:
* Formed every 30 June 2017-2025 from annual (ARY) rows filed before that day (the newest within 500 days);
  US common stocks reporting in US dollars; financials, real estate and utilities left out (their book value
  means something else); market cap at least $300M (Sharadar DAILY); at least $1M a day traded; price >= $1.
* Intangible capital = 5 x R&D + 1.2 x SG&A of the latest fiscal year. That is the steady-state stock of a
  flow that grows 5% a year and wears out at 15% a year (R&D), with 30% of SG&A counted as brand and
  organisation capital wearing out at 20% a year: R&D / (0.05 + 0.15) and 0.3 x SG&A / (0.05 + 0.20).
  (Sharadar's annual history starts with fiscal 2016, too short to build the stock year by year.)
* Three cheapest fifths of the universe, equal weight, held 12 months:
  - INT: highest (book equity + intangible capital) / market cap;
  - BM: highest book equity / market cap (plain value, the thing being fixed);
  - EP: highest net income / market cap among profitable firms (cheapest on P/E).
* Delisted names settle at the last trade if acquired, else half of it; round trip 1%. Compared with SPY,
  IWM and the whole universe equal-weighted. Formations 2017-2020 = training, 2021-2025 = sealed.
  Nothing was tuned.

Returns are 12 months after each 30 June, net of a 1% round trip. "Yearly avg" weighs each formation year equally; "without best year" drops each rule's own best year; "Years ahead" = years the rule's mean beat SPY.

| Rule, period | Picks | Yearly avg | Median | Without best 5 | Without best year | vs universe | vs SPY | Lost >30% | Years ahead of SPY |
|---|---|---|---|---|---|---|---|---|---|
| Intangible-adjusted B/M, train 2017-20 | 1549 | +24.1% | +5.6% | +20.8% | -2.9% | +5.7% | +5.7% | 25% | 2 of 4 |
| Intangible-adjusted B/M, sealed 2021-25 | 2093 | +12.3% | -5.2% | +6.1% | -4.4% | +4.1% | -1.8% | 29% | 1 of 5 |
| Plain B/M, train 2017-20 | 1549 | +19.9% | +4.0% | +16.8% | -6.8% | +1.5% | +1.4% | 23% | 2 of 4 |
| Plain B/M, sealed 2021-25 | 2093 | +13.4% | -0.4% | +7.9% | +0.3% | +5.2% | -0.7% | 23% | 1 of 5 |
| Cheapest P/E, train 2017-20 | 1549 | +17.5% | +6.1% | +15.3% | -5.3% | -0.9% | -0.9% | 19% | 1 of 4 |
| Cheapest P/E, sealed 2021-25 | 2093 | +9.9% | +3.7% | +8.1% | +4.7% | +1.7% | -4.2% | 17% | 1 of 5 |
| Universe (equal wt), train 2017-20 | 1937/yr | +18.4% | | | | | -0.0% | | |
| SPY / IWM, train 2017-20 | | +18.4% / +17.0% | | | | | | | |
| Universe (equal wt), sealed 2021-25 | 2095/yr | +8.2% | | | | | -5.9% | | |
| SPY / IWM, sealed 2021-25 | | +14.1% / +9.2% | | | | | | | |

| Formed | Universe | SPY | IWM | Intangible B/M | Plain B/M | Cheapest P/E |
|---|---|---|---|---|---|---|
| 2017 | +18.4% | +14.5% | +18.5% | +18.4% | +15.1% | +11.0% |
| 2018 | -4.3% | +11.2% | -4.4% | -14.3% | -14.8% | -7.8% |
| 2019 | -4.4% | +7.1% | -7.8% | -12.8% | -20.6% | -19.0% |
| 2020 | +64.0% | +40.9% | +61.9% | +105.1% | +99.9% | +85.8% |
| 2021 | -28.7% | -10.6% | -25.4% | -22.5% | -11.6% | -12.4% |
| 2022 | +14.5% | +19.4% | +12.4% | +5.8% | +8.6% | +19.0% |
| 2023 | +4.3% | +24.7% | +8.9% | +0.0% | +5.8% | +9.7% |
| 2024 | +7.5% | +14.7% | +9.6% | -0.8% | -1.6% | +2.5% |
| 2025 | +43.4% | +22.2% | +40.7% | +78.9% | +65.8% | +30.7% |

Intangible rule, biggest contributors: SNDK 2025 +4913%, ERAS 2025 +1342%, TERN 2025 +1319%, AMC 2020 +1220%, FTSV 2019 +800%.
Intangible rule, sectors: Healthcare 885, Consumer Cyclical 683, Industrials 514, Technology 512, Energy 354, Communication Services 296. Median share of adjusted book that is intangible: 48%.
Overlap with plain B/M picks: 69%.
