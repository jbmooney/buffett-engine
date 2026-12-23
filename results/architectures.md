# Four architectures against SPY: sealed 2021-2025 test (Sharadar, $0 AI)

Requested by Jonathan on 21 Dec 2026. Code: `run_architectures.py` (simulator, signals, leak audit) and
`run_arch_phase1.py` (point-in-time Phase 1 screens from EDGAR). Raw results: `results/arch/`.

## Verdict

Only two of the four cleared the bar you set: beating SPY net of costs in the sealed window, and still
beating it once the single best stock is removed.

- **A2, the barbell (70% cap-weighted momentum, 30% biotechs below cash):** +22.2% a year against SPY's
  +14.7%, and +19.7% without NVDA. That's the only one that also stays (just) above SPY with its top three
  stocks removed (+15.1%).
- **C2, the cap-weighted Phase 1 top 15 with no DCF:** +18.6% against +14.7%, and +19.7% without Apple.
  Remove its top three (Apple, NVIDIA, Arista) and it falls to +7.0%.
- **B, panic-only value, lost:** +7.3% against +14.7%. It bought steady small businesses in the 2022 and
  2025 sell-offs and they lagged the rebound.
- **D, trend-filtered concentration, lost badly:** +3.5% with a -53% drawdown. Its 2017-2020 winner was the
  worst performer out of sample.

Neither winner beats SPY on risk. Both have lower Sortino ratios than SPY in 2021-2025 (A2 1.13, C2 1.12,
SPY 1.29) and deeper drawdowns (A2 -47%, C2 -31%, SPY -24.5%). Both make their extra return by holding
the market's biggest winners in a concentrated way, and A2 also needs a handful of biotech multi-baggers.

**Recommendation: A2 is the only architecture worth putting in place of the current paper-fund rules,
and only on paper.** Here's why A2 and not C2:
1. A2 is the only one still at or above SPY without its top three names.
2. Its two halves fail at different times. The biotech sleeve made $75k of A2's $170k sealed-window gain
   from 92 names, and its losses are capped because each name was bought below its cash.
3. Each half rests on evidence older than this project: 12-1 momentum is a factor documented since the 1990s,
   and cash-backed biotechs are a structural mispricing.

C2's edge is mostly "own Apple and NVIDIA in size". SPY already does that.

What A2 costs you: a -47% drawdown in 2022 against SPY's -24.5%, and two losing years in a row against SPY
(2021 -5% while SPY made +30%; 2022 -20% against -18%). If you couldn't sit through that with real money,
A2 isn't for you, however good the average looks.

## Honesty caveats (read before trusting any number above)

1. **The sealed window wasn't fully unseen for the ideas.** The code chose each variant on 2017-2020 only,
   and that choice was committed and pushed before the 2021-2025 run (commit ea218aa). But architectures A
   and C came from an outside review written after earlier tests had already shown 2018-2026 results
   (`results/barbell.md`, `results/cash_biotech.md`). The parameter choice is out of sample. The choice of
   idea is not fully out of sample. Only the forward paper record is clean.
2. **Concentration.** Remove the top three contributors and almost all the edge goes. These checks were run
   after the sealed run as diagnostics, and nothing was chosen on them:
   | Sealed 2021-2025 | CAGR | Without top 1 | Without top 3 |
   |---|---|---|---|
   | A2 barbell | +22.2% | +19.7% | +15.1% (no NVDA, PLTR, OLMA) |
   | A2's momentum core alone (100%, top 25) | +18.2% | | +7.0% (no NVDA, PLTR, APP) |
   | C2 Phase 1 top 15 | +18.6% | +19.7% | +7.0% (no AAPL, NVDA, ANET) |
   | SPY | +14.7% | | |
3. **One regime.** 2023-2025 was an unusually narrow, AI-led market that rewarded momentum and cap-weighted
   quality. Five years is one draw.
4. **Costs.** Megacaps are charged 0.10% a side (a new tier above $100M a day; every other tier is the
   fund's own). The house 0.5% for megacaps costs A2 about 2 points a year and C2 about 0.3 (table below);
   both still beat SPY.
5. **B couldn't really be trained.** Sharadar's annual history starts in fiscal 2016 and the watchlist needs
   4 years, so the only panic it could buy in 2017-2020 was March 2020. The December 2018 trigger found an
   empty watchlist.

## Side-by-side

All figures: a $100k portfolio simulated day by day, net of costs. Idle money sits in SPY. Each window starts
fresh from $100k. "Without top stock" re-runs the window with the biggest dollar contributor removed from the
universe, so the next-ranked name takes its place. Chosen = best 2017-2020 CAGR within the architecture,
locked before the test.

| Variant | Chosen on 2017-20 | 2017-20 CAGR | vs SPY | Max DD | Sortino | Without top stock | 2021-25 CAGR (sealed) | vs SPY | Max DD | Sortino | Without top stock | Beat SPY both ways in 2021-25? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 core 80% top 30 + biotech 20% |  | +31.9% | +16.2% | -32.6% | 1.61 | +28.0% (no TSLA) | +20.3% | +5.6% | -37.1% | 1.05 | +20.4% (no NVDA) | yes |
| A2 core 70% top 25 + biotech 30% | **yes** | +32.7% | +17.0% | -33.0% | 1.67 | +29.2% (no TSLA) | +22.2% | +7.5% | -47.4% | 1.13 | +19.7% (no NVDA) | yes |
| B1 SPY -15% trigger, 18-month stop | **yes** | +17.6% | +1.9% | -36.4% | 1.13 | +16.9% (no PBI) | +7.3% | -7.3% | -32.4% | 0.69 | +6.0% (no GM) | no |
| B2 SPY -15% trigger, 12-month stop |  | +17.6% | +1.9% | -36.4% | 1.13 | +16.9% (no PBI) | +7.1% | -7.5% | -32.4% | 0.68 | +5.8% (no GM) | no |
| B3 B1 + watchlist-count trigger |  | +16.5% | +0.8% | -37.4% | 1.08 | +14.9% (no IDT) | +6.2% | -8.5% | -32.4% | 0.60 | +5.7% (no GM) | no |
| C1 Phase 1 top 25 cap-weighted |  | +29.8% | +14.1% | -31.4% | 1.72 | +18.6% (no AAPL) | +23.3% | +8.6% | -30.9% | 1.40 | +14.6% (no NVDA) | no |
| C2 Phase 1 top 15 cap-weighted | **yes** | +34.9% | +19.2% | -29.6% | 1.87 | +21.2% (no AAPL) | +18.6% | +3.9% | -31.4% | 1.12 | +19.7% (no AAPL) | yes |
| D1 top 20, 200-day filter monthly |  | +23.9% | +8.2% | -28.9% | 1.29 | +20.7% (no NVDA) | +8.2% | -6.5% | -42.2% | 0.59 | +7.6% (no NVDA) | no |
| D2 top 15, 200-day filter monthly | **yes** | +24.9% | +9.2% | -31.0% | 1.29 | +20.6% (no NVDA) | +3.5% | -11.2% | -53.3% | 0.38 | +0.2% (no NVDA) | no |
| D3 top 20, 200-day exit daily |  | +23.3% | +7.6% | -30.7% | 1.29 | +19.6% (no NVDA) | +8.0% | -6.7% | -43.3% | 0.59 | +4.9% (no NVDA) | no |
| SPY |  | +15.7% | +0.0% | -33.7% | 1.13 |  | +14.7% | +0.0% | -24.5% | 1.29 |  |  |

| Variant | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|
| A2 core 70% top 25 + biotech 30% | +24.4% | +3.1% | +46.8% | +64.6% | -5.2% | -20.4% | +55.3% | +61.9% | +43.1% |
| B1 SPY -15% trigger, 18-month stop | +20.7% | -4.6% | +31.2% | +26.5% | +30.4% | -24.4% | +13.2% | +24.9% | +2.1% |
| C2 Phase 1 top 15 cap-weighted | +24.7% | -0.8% | +65.9% | +61.2% | +36.1% | -23.9% | +41.1% | +29.1% | +23.8% |
| D2 top 15, 200-day filter monthly | +39.7% | +9.9% | +20.5% | +31.4% | -14.7% | -34.2% | +15.0% | +79.3% | +2.6% |
| SPY | +20.8% | -4.6% | +31.2% | +18.3% | +30.5% | -18.2% | +26.2% | +24.9% | +17.7% |

| Chosen variant, megacaps at the fund's 0.5% a side | 2017-20 CAGR | 2021-25 CAGR | 2021-25 vs SPY |
|---|---|---|---|
| A2 core 70% top 25 + biotech 30% | +29.7% | +19.9% | +5.2% |
| B1 SPY -15% trigger, 18-month stop | +17.6% | +7.3% | -7.4% |
| C2 Phase 1 top 15 cap-weighted | +34.7% | +18.3% | +3.7% |
| D2 top 15, 200-day filter monthly | +21.2% | +0.8% | -13.9% |


## Point-in-time leak audit

- **Filings.** Every fundamental comes from Sharadar's as-reported dimensions (ARQ, ART, ARY), filtered to
  `datekey` (filing date) strictly before the decision date, which is the first calendar day of the month.
  C's Phase 1 screen uses EDGAR facts with a filed date on or before 31 March, and trades the first trading
  day of April.
- **Prices.** Signals (12-1 momentum, 200-day average, SPY drawdown, market cap, 30-day dollar volume for the
  cost tier and liquidity floor) use closes up to the day before the fill. Fills are at the close of the first
  trading day on or after the decision date. Daily exits (B's value and time stops, D3's 200-day exit) read
  yesterday's close and trade today's.
- **Universe rebuild.** Each month the $10B+ universe comes from Sharadar DAILY market cap the day before.
  The biotech list and the value watchlist are rebuilt monthly from filings before the date. The S&P 500
  membership for C is the list as it stood on each 31 March. Companies later delisted, acquired or bankrupt
  are all included. A delisted holding settles at its last trade (acquisitions, ticker changes) or half of it
  (everything else), and the proceeds go to SPY.
- **Mechanical test.** For four decision dates, every signal was recomputed from a copy of the data with all
  filings dated on or after the decision date, and all prices from the fill day onward, deleted. The outputs
  were identical:

| Decision date | Signal | Names | Full data vs data cut off before the date |
|---|---|---|---|
| 2018-07-01 | large-cap signals | 533 | identical |
| 2018-07-01 | biotech list | 2 | identical |
| 2018-07-01 | value watchlist | 0 | identical |
| 2020-04-01 | large-cap signals | 430 | identical |
| 2020-04-01 | biotech list | 3 | identical |
| 2020-04-01 | value watchlist | 694 | identical |
| 2022-10-01 | large-cap signals | 565 | identical |
| 2022-10-01 | biotech list | 21 | identical |
| 2022-10-01 | value watchlist | 459 | identical |
| 2025-05-01 | large-cap signals | 641 | identical |
| 2025-05-01 | biotech list | 19 | identical |
| 2025-05-01 | value watchlist | 445 | identical |

- **Known small leaks, not fixed.** Sector, industry and SIC codes (used to pick biotechs and to exclude
  tech, financials, real estate and airlines in B) are Sharadar's current labels, not as-of labels. Yahoo
  supplies SPY. `trap_score` is not used anywhere.
