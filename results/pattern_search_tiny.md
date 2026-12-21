# What would have beaten the market? Pattern search with a sealed test (Sharadar 2017-2026): tiny listed stocks

Universe: 404 tiny listed US stocks a month on average (no financials or real estate, $5M-$300M, price >= $0.50, $10k-$250k a day). Strategies buy the top 30 each month and hold 12 months, paying 6-10% round trip (3-5% a side).

## Search on 2017-2020 (train only)

| Feature | Direction | Train score |
|---|---|---|
| gross_profit_to_assets | high | 0.94 |
| book_to_price | low | 0.36 |
| momentum_12_1 | high | 0.05 |
| near_52w_high | low | 0.01 |
| earnings_yield | low | -0.02 |
| debt_to_assets | high | -0.08 |
| sales_to_price | high | -0.17 |
| size | low | -0.24 |
| cash_flow_yield | high | -0.33 |
| revenue_growth | high | -0.42 |
| free_cash_flow_yield | high | -0.42 |
| earnings_change | high | -0.44 |
| reversal_1m | low | -0.47 |
| dilution_2y | low | -0.49 |
| dividend_yield | low | -0.58 |
| return_on_assets | high | -0.59 |
| cash_to_price | high | -0.69 |
| stock_pay_to_price | high | -0.75 |
| accruals | low | -0.77 |
| volatility | low | -0.94 |
| buyback_yield | low | -1.30 |
| liquidity | low | -1.36 |

Greedy composite (train score 1.22): high gross_profit_to_assets, low dividend_yield
Broad composite (every feature scoring >= 0.5 alone): high gross_profit_to_assets
Machine-learned model: gradient-boosted trees (depth 3, 200 rounds) on all 22 features.

Patterns tried on the training years: 108. Three finalists go to the sealed test.

## Sealed test: formation months 2022-01 to 2025-11, scored once

| Strategy | Avg 12-month return (after costs) | vs IWM | vs SPY | Months ahead of IWM | Calendar years ahead of IWM |
|---|---|---|---|---|---|
| Greedy composite | -5.3% | -17.3% | -22.7% | 13% | 0/4 |
| Broad composite | -5.0% | -16.9% | -22.4% | 11% | 0/4 |
| Machine-learned model | +0.8% | -11.2% | -16.6% | 32% | 1/4 |
| Textbook factors (not fitted) | +0.0% | -11.9% | -17.4% | 17% | 0/4 |
| Whole universe, equal weight (no costs) | -3.0% | -15.0% | -20.4% | 4% | |
| IWM | +12.0% | | | | |
| SPY | +17.4% | | | | |

