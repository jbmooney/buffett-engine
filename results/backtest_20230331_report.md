# Out-of-sample screener test: S&P 500 as of 2023-03-31

Universe: the 503 index members on that date, including companies since acquired or renamed. Only filings made by 2023-03-31 were used (the decade window is 2013–2022, since XBRL starts around 2009). Unmapped to SEC data: 11 (ANSS, CDAY, CTLT, CTRA, DISH, FLT, FRC, PEAK, RE, TECH, WBD). Too little XBRL history: 13.

Holding period 2023-03 to 2026-12 (3.8 years), total return with dividends, equal-weighted.

| Portfolio | Names with prices | Total return | Per year |
|---|---|---|---|
| Top 25 by screener | 25 of 25 | +51% | +11.6% |
| Rest of main group | 351 of 360 | +59% | +13.1% |
| Top 50, ≥25% below value | 4 of 4 | +13% | +3.4% |
| ...and no trap flags | 3 of 3 | +9% | +2.3% |
| Top 50, ≥25% below mid-cycle value | 1 of 1 | +87% | +18.2% |
| ...and no trap flags  | 1 of 1 | +87% | +18.2% |
| SPY | | +78% | +16.6% |

- Top 50, ≥25% below value: REGN (+27%), RHI (-48%), EXPD (+87%), NVR (-12%)
- ...and no trap flags: RHI (-48%), EXPD (+87%), NVR (-12%)
- Top 50, ≥25% below mid-cycle value: EXPD (+87%)
- ...and no trap flags: EXPD (+87%)

Trap flags among the top 50: FFIV: fading_roic; REGN: peak_margin; CDNS: peak_margin; PCAR: fading_roic; ANET: peak_margin, fading_roic; MO: shrinking; SPGI: fading_roic; MCO: fading_roic; BIIB: shrinking, fading_roic

Names without a price today were acquired or delisted; their returns are missing, not zero.

## The top 25 as screened then

| # | Then | Now | Passed | Total return since |
|---|---|---|---|---|
| 1 | TXN | TXN | 7/7 | +62% |
| 2 | KLAC | KLAC | 7/7 | +264% |
| 3 | AMAT | AMAT | 7/7 | +155% |
| 4 | JKHY | JKHY | 7/7 | +3% |
| 5 | SWKS | SWKS | 7/7 | -25% |
| 6 | GRMN | GRMN | 7/7 | +191% |
| 7 | MNST | MNST | 6/6 | +63% |
| 8 | FFIV | FFIV | 6/7 | +204% |
| 9 | AAPL | AAPL | 6/7 | +102% |
| 10 | BF.B | BF.B | 6/7 | -53% |
| 11 | MSFT | MSFT | 6/7 | +52% |
| 12 | CPRT | CPRT | 6/7 | -12% |
| 13 | REGN | REGN | 6/7 | +27% |
| 14 | EW | EW | 6/7 | +29% |
| 15 | IDXX | IDXX | 6/7 | +40% |
| 16 | ROL | ROL | 6/7 | +2% |
| 17 | ADP | ADP | 6/7 | +49% |
| 18 | MTD | MTD | 6/7 | +9% |
| 19 | JNJ | JNJ | 6/7 | +84% |
| 20 | RMD | RMD | 6/7 | +13% |
| 21 | CHD | CHD | 6/7 | +30% |
| 22 | EL | EL | 6/7 | -54% |
| 23 | ROK | ROK | 6/7 | +38% |
| 24 | RHI | RHI | 6/7 | -48% |
| 25 | ORLY | ORLY | 6/7 | +52% |
