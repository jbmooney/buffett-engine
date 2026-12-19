# Owner-earnings DCF fixes on Sharadar (backlog items 15 and 24)

31,411 company-months, 983 companies, monthly Apr 2022 - Dec 2025, next 12 months. Universe median +8.4%, mean +14.2%, lost >30% 8%.

| Variant | Valued (>0) | In buy zone | Buy zone median | Buy zone mean | Buy zone lost >30% | Cheapest fifth median | Dearest fifth median | Cheapest fifth ahead (years) |
|---|---|---|---|---|---|---|---|---|
| live | 81% | 11.2% | +8.7% | +14.8% | 8% | +8.8% | +6.9% | 2/4 |
| sbc | 77% | 9.7% | +8.7% | +14.8% | 8% | +8.7% | +7.0% | 2/4 |
| greenwald | 83% | 14.5% | +9.1% | +14.5% | 8% | +9.1% | +8.9% | 2/4 |
| neg_growth | 79% | 10.9% | +9.2% | +15.0% | 8% | +8.8% | +8.1% | 2/4 |
| midcycle | 77% | 6.1% | +9.5% | +16.2% | 8% | +8.4% | +8.0% | 2/4 |
| all | 74% | 7.4% | +10.3% | +16.5% | 8% | +8.5% | +8.9% | 2/4 |

## Reading

- No variant gives the large-cap DCF a real edge here: the cheapest fifth beat the dearest in only 2 of 4 years
  for every variant, and buy-zone names did about as well as the universe (+8.4% median). This agrees with the
  earlier survivorship-free test (results/backtest_summary.md): on big companies the DCF matches the market.
- Doing all the fixes together is the most conservative (7% of company-months in the buy zone vs 11%) and its
  buy zone did slightly better (+10.3% vs +8.7% median, +16.5% vs +14.8% mean, same 8% losing >30%). Small
  gap, only 4 years of cohorts (Sharadar annual data starts in fiscal 2016), so not evidence of an edge.
- Decision: the S&P 500 quality picks stay an unfunded shadow. Propose switching the shadow's valuation to
  "all" at the March 2027 quarterly review, on the grounds that stock pay and growth capex are real costs,
  not on these returns. Re-run when more years of data exist.
