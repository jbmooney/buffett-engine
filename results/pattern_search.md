# What would have beaten the market? Pattern search with a sealed test (Sharadar 2017-2026)

Universe: 2083 liquid US stocks a month on average (no financials or real estate, $50M-$10B, price >= $2, >= $250k a day). Strategies buy the top 30 each month and hold 12 months, paying the fund's round-trip costs (1-4%).

## Search on 2017-2020 (train only)

| Feature | Direction | Train score |
|---|---|---|
| liquidity | high | 1.73 |
| debt_to_assets | high | 0.88 |
| reversal_1m | high | 0.68 |
| cash_flow_yield | low | 0.65 |
| free_cash_flow_yield | low | 0.59 |
| book_to_price | low | 0.52 |
| stock_pay_to_price | high | 0.52 |
| gross_profit_to_assets | high | 0.51 |
| cash_to_price | high | 0.51 |
| earnings_yield | low | 0.47 |
| buyback_yield | high | 0.47 |
| momentum_12_1 | low | 0.47 |
| sales_to_price | high | 0.44 |
| near_52w_high | low | 0.40 |
| dilution_2y | low | 0.39 |
| size | low | 0.18 |
| dividend_yield | high | 0.07 |
| accruals | high | 0.04 |
| return_on_assets | low | -0.26 |
| revenue_growth | low | -0.26 |
| volatility | low | -0.59 |
| earnings_change | low | -0.72 |

Greedy composite (train score 1.73): high liquidity
Broad composite (every feature scoring >= 0.5 alone): high liquidity, high debt_to_assets, high reversal_1m, low cash_flow_yield, low free_cash_flow_yield, low book_to_price, high stock_pay_to_price, high gross_profit_to_assets, high cash_to_price
Machine-learned model: gradient-boosted trees (depth 3, 200 rounds) on all 22 features.

Patterns tried on the training years: 88. Three finalists go to the sealed test.

## Sealed test: formation months 2022-01 to 2025-11, scored once

| Strategy | Avg 12-month return (after costs) | vs IWM | vs SPY | Months ahead of IWM | Calendar years ahead of IWM |
|---|---|---|---|---|---|
| Greedy composite | +12.5% | +0.6% | -4.9% | 53% | 2/4 |
| Broad composite | +5.0% | -7.0% | -12.4% | 26% | 1/4 |
| Machine-learned model | -2.1% | -14.1% | -19.5% | 9% | 0/4 |
| Whole universe, equal weight (no costs) | +10.0% | -2.0% | -7.4% | 30% | |
| IWM | +12.0% | | | | |
| SPY | +17.4% | | | | |

## Textbook factors, directions fixed from published research (run after the finalists, one test, no search)

Equal-weight rank mix of high earnings yield, high free-cash-flow yield, high gross profit / assets, high 12-1 momentum,
low 2-year dilution, high buyback yield, low volatility. Top 30 a month, 12-month hold, after costs.

| Period | Textbook mix | IWM | SPY | Universe (equal weight) | Months ahead of IWM | Years ahead of IWM |
|---|---|---|---|---|---|---|
| 2017-07 to 2020-12 | +13.5% | +16.4% | +17.6% | +19.8% | 26% | 1/4 |
| 2022-01 to 2025-11 | +12.6% | +12.0% | +17.4% | +10.0% | 55% | 2/4 |
| All 2017-07 to 2025-11 | +10.7% | +10.9% | +15.5% | +10.7% | 46% | 4/9 |

## Reading

- The search on 2017-2020 learned that era's fashion (big, liquid, expensive, low cash-flow stocks). Out of sample it
  failed: the broad mix -7% a year vs IWM, the machine-learned model -14%. The best finalist (just "most liquid
  stocks") matched IWM. This is what overfitting looks like.
- The textbook factor mix, chosen without looking at this data, matched IWM and the equal-weight universe and lagged
  SPY by about 5 points a year. Nothing tried on US stocks below $10B beat the S&P 500 in this decade: the decade
  belonged to the largest companies (SPY +15.5% vs IWM +10.9% on these windows).
- One decade is one regime. The factor evidence spans ~90 years and many markets, but this data cannot confirm it
  and cannot promise it returns.
