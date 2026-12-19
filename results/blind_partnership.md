# Blinded backtest of the Partnership engine (Sharadar, June 2017-2025)

Each June the engine read blinded filings (no names, tickers or calendar years) for that date's candidates: up to 55 generals/hidden assets (least trap-like first) and 8 workouts through the kill filter, up to 12 survivors through the analyst, then the bear case. Picks sized by the live portfolio rules, held 12 months; unfilled weight earns T-bills. Delisted names count (acquisition price, or half the last trade).

| June | Picks | Picks + T-bills | All candidates (mean) | Candidates (median) | IWM |
|---|---|---|---|---|---|
| 2017 | (cash) | +1.1% | +23.0% | +4.7% | +19.3% |
| 2018 | (cash) | +2.1% | -17.8% | -11.6% | -10.0% |
| 2019 | (cash) | +1.5% | -24.6% | -29.3% | -2.0% |
| 2020 | SBBX +9% | +0.6% | +151.6% | +98.3% | +63.5% |
| 2021 | (cash) | +0.0% | -4.3% | -5.7% | -16.5% |
| 2022 | VHC -10% | +1.3% | +0.3% | -15.8% | -2.0% |
| 2023 | (cash) | +5.3% | +11.8% | +7.8% | +14.0% |
| 2024 | (cash) | +4.7% | +4.4% | +0.4% | +1.7% |
| 2025 | (cash) | +3.9% | +46.8% | +23.1% | +43.3% |

Compound per year: engine +2.3%, all candidates +13.6%, IWM +9.9%.

## Did each AI step help?

- Kill filter, killed: 268 reads, median -5.5%, mean +39.6%, lost >30% 32%
- Kill filter, survived: 291 reads, median +1.3%, mean +15.1%, lost >30% 16%
- Analyst pass (after quote and bear checks): 2 reads, median -0.3%, mean -0.3%, lost >30% 0%
- Analyst fail: 106 reads, median +0.9%, mean +14.7%, lost >30% 14%

API cost about $20.02.

Hindsight can only flatter these picks: treat a win as a ceiling and a loss as decisive. The forward paper fund decides.

## Reading (19 Dec 2026)

- Audit: no look-ahead. Every workout's deal filing predates its June date (SBBX: merger proxy filed 8 May 2020);
  filings were found for 559 of 567 candidates. Cost $20.02 (plus $28.77 for the invalid first run).
- The answer is a clear no for the engine as written. The analyst passed 2 of 108 reads in nine years, so the
  fund sat in T-bills: +2.3% a year vs IWM +9.9%. Hindsight could only have flattered this, so the loss is decisive.
- Looser readings of the same answers (computed afterwards, no extra cost) also fail: the analyst's top 5 a year by
  its own rank +1.3% a year, top 5 by conservative value / price +4.3%.
- The kill filter is a good risk filter but not a return source. Survivors lost >30% half as often as killed names
  (16% vs 32%, median +1.3% vs -5.5%), but the killed names include the multi-baggers (mean +39.6%). Equal-weight
  baskets: survivors +10.5% a year, killed +27.5%, IWM +9.9%, before trading costs in thinly traded stocks.
- What this means: the AI reading, as built, avoids losers but does not find winners. The live fund will mostly hold
  T-bills until that changes. Proposed next (no rule change in the live fund): track a no-AI shadow of the
  least-trap candidates (top 10 by trap_score each June: +17.5% a year here, but trap_score was fitted on this same
  period and 2020 alone was +142%, so it is in-sample) and test a looser AI buy rule only as a shadow.
