# SPY-core + right-tail barbell, and Phase 1 quality without the DCF (Sharadar, $0)

1. "SPY-core + right-tail barbell": 70% large-cap momentum (top 30 by 12-1 momentum among $10B+ companies after    dropping the bottom 20% by quality, cap-weighted), 20% biotechs below net cash with 2+ years of runway    ($250k/day floor, equal weight), 10% SPY; sleeves rebalanced to those weights monthly. 2. Phase 1 quality, no DCF: the top 25 of each survivorship-free S&P 500 screen (2017/19/21/23), cap-weighted,    bought and held to the end of the data, against SPY.

Unlike the earlier tests, returns here are an investable portfolio path: each sleeve is split into 12 monthly slots, one re-formed each month and held 12 months (so a month's portfolio holds 12 cohorts, value-weighted), round-trip costs charged at each re-formation, delisted names settled at the deal price or half the last trade. Compound annual growth, yearly returns, worst drawdown (month-end) and correlations are reported.

The barbell's parts were chosen after seeing 2017-2025, so its backtest is in-sample by construction: it checks the portfolio arithmetic (drawdowns, diversification), not whether the idea has an edge. Only the forward shadow can show that.

## Test 1. The barbell, 2018-07 to 2026-11 (after a 12-month phase-in)

| Portfolio | Compound per year | Volatility | Worst drawdown |
|---|---|---|---|
| Barbell 70/20/10 | +19.6% | 25.9% | -39.1% |
| Momentum sleeve (cap-weighted, quality floor) | +18.4% | 27.9% | -40.3% |
| Biotech sleeve (below net cash, 2y runway) | +19.3% | 42.1% | -58.2% |
| SPY | +14.4% | 17.0% | -22.4% |

| Year | Barbell 70/20/10 | Momentum sleeve (cap-weighted, quality floor) | Biotech sleeve (below net cash, 2y runway) | SPY |
|---|---|---|---|---|
| 2018 | -1.9% | -8.5% | +21.3% | +2.5% |
| 2019 | +0.8% | +5.1% | -22.3% | +13.8% |
| 2020 | +67.0% | +52.7% | +140.2% | +20.0% |
| 2021 | +17.9% | +32.9% | -29.0% | +26.5% |
| 2022 | -21.7% | -24.4% | -21.8% | -9.7% |
| 2023 | +11.5% | +4.6% | +31.6% | +14.0% |
| 2024 | +82.0% | +100.5% | +39.1% | +34.0% |
| 2025 | +32.4% | +29.9% | +45.8% | +14.3% |
| 2026 | +9.9% | +3.0% | +31.5% | +11.5% |

Monthly return correlations: momentum vs biotech +0.45; biotech vs SPY +0.49; momentum vs SPY +0.80.

Worst months for the barbell: 2020-04 -17.4% (SPY -18.0%), 2022-02 -16.5% (SPY -4.3%), 2022-05 -15.9% (SPY -9.3%), 2019-01 -15.6% (SPY -9.9%), 2018-11 -11.8% (SPY -6.7%).

## Test 2. Phase 1 quality screen, top 25, cap-weighted, no DCF, buy and hold

| Screen date | Names priced | Top 25 cap-weighted | Top 25 equal weight | SPY | Biggest weights |
|---|---|---|---|---|---|
| 2017-04 | 25 | +18.1%/yr | +13.1%/yr | +13.9%/yr | AAPL, JNJ, INTC, IBM |
| 2019-04 | 25 | +20.4%/yr | +12.8%/yr | +14.3%/yr | AAPL, JNJ, TXN, SBUX |
| 2021-04 | 25 | +15.4%/yr | +9.4%/yr | +12.2%/yr | AAPL, JNJ, TXN, AMAT |
| 2023-04 | 25 | +16.5%/yr | +12.0%/yr | +17.7%/yr | AAPL, MSFT, JNJ, TXN |
