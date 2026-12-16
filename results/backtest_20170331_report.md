# Out-of-sample screener test: S&P 500 as of 2017-03-31

Universe: the 506 index members on that date, including companies since acquired or renamed. Only filings made by 2017-03-31 were used (the decade window is 2007–2016, since XBRL starts around 2009). Unmapped to SEC data: 4 (BBBY, DISH, MYL, WYND). Too little XBRL history: 39.

Holding period 2017-03 to 2026-12 (9.8 years), total return with dividends, equal-weighted.

| Portfolio | Names with prices | Total return | Per year |
|---|---|---|---|
| Top 25 by screener | 23 of 25 | +233% | +13.1% |
| Rest of main group | 210 of 251 | +251% | +13.8% |
| Top 50, ≥25% below value | 5 of 5 | +262% | +14.1% |
| ...and no trap flags | 2 of 2 | +81% | +6.3% |
| Top 50, ≥25% below mid-cycle value | 4 of 4 | +325% | +16.0% |
| ...and no trap flags  | 2 of 2 | +81% | +6.3% |
| SPY | | +243% | +13.5% |

- Top 50, ≥25% below value: GILD (+224%), AAPL (+886%), BIIB (+10%), QCOM (+253%), CPRI (-62%)
- ...and no trap flags: GILD (+224%), CPRI (-62%)
- Top 50, ≥25% below mid-cycle value: GILD (+224%), AAPL (+886%), QCOM (+253%), CPRI (-62%)
- ...and no trap flags: GILD (+224%), CPRI (-62%)

Trap flags among the top 50: TXN: peak_margin; LYB: shrinking, peak_margin; BKNG: fading_roic; CHRW: fading_roic; MNST: fading_roic; XLNX: fading_roic; AAPL: fading_roic; BIIB: peak_margin; BF.B: peak_margin; TPR: shrinking, fading_roic; VAR: fading_roic; IBM: shrinking; CL: shrinking; MMM: shrinking; WU: shrinking; LMT: fading_roic; ORCL: shrinking, fading_roic; MSFT: fading_roic; SPGI: peak_margin; QCOM: shrinking; SBUX: peak_margin; WAT: fading_roic; COL: fading_roic; BCR: fading_roic; RAI: peak_margin; ROK: shrinking; KO: shrinking, fading_roic

Names without a price today were acquired or delisted; their returns are missing, not zero.

## The top 25 as screened then

| # | Then | Now | Passed | Total return since |
|---|---|---|---|---|
| 1 | GILD | GILD | 6/6 | +224% |
| 2 | GRMN | GRMN | 6/6 | +579% |
| 3 | TXN | TXN | 6/6 | +339% |
| 4 | LYB | LYB | 6/7 | -13% |
| 5 | BKNG | BKNG | 5/5 | +111% |
| 6 | CHRW | CHRW | 5/5 | +122% |
| 7 | MNST | MNST | 5/5 | +281% |
| 8 | XLNX |  | 5/5 | n/a (delisted/acquired) |
| 9 | AAPL | AAPL | 5/6 | +886% |
| 10 | BIIB | BIIB | 5/6 | +10% |
| 11 | INTU | INTU | 5/6 | +151% |
| 12 | BF.B | BF.B | 5/6 | -9% |
| 13 | TPR | TPR | 5/6 | +272% |
| 14 | VAR |  | 5/6 | n/a (delisted/acquired) |
| 15 | ISRG | ISRG | 5/6 | +382% |
| 16 | JNJ | JNJ | 5/6 | +168% |
| 17 | IDXX | IDXX | 5/6 | +352% |
| 18 | EW | EW | 5/6 | +239% |
| 19 | IBM | IBM | 5/6 | +142% |
| 20 | CL | CL | 5/6 | +63% |
| 21 | ADP | ADP | 5/6 | +268% |
| 22 | MMM | MMM | 5/6 | +53% |
| 23 | MTD | MTD | 5/6 | +247% |
| 24 | FAST | FAST | 5/6 | +411% |
| 25 | INTC | INTC | 5/6 | +80% |
