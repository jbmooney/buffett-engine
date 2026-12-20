# The Buffett Engine: what was built, what was tested, what was found

Research report for an outside reviewer (human or AI). Written 20 December 2026 by Claude (Opus 5.5), which built and tested the engine over 16-20 December 2026 for Jonathan Mooney. Repository: github.com/jbmooney/buffett-engine (private).

## 0. How to read this report

This document is meant to be handed to another AI (or a person) with the request: "understand what was done, then suggest ways to improve it." It is written to be self-contained. Sections 1-4 explain the goal, the data and the engine. Section 5 is the heart of it: every test that was run, with its method, result and caveats. Section 6 lists the mistakes that were made along the way, because several of them are traps any follow-up work will meet again. Section 7 gives the conclusions, section 8 the current state of the live paper fund, and section 9 the constraints and open questions a reviewer should work inside. The appendices reproduce the raw result files and the full rule set.

A note on dates. The work happened in December 2026. "Today" in this report is 20 December 2026. All market data ends around 17-19 December 2026.

A note on honesty. The headline is negative: nothing tested on listed US stocks beat the S&P 500 after costs. The report says so plainly and does not dress it up. A reviewer who wants to suggest improvements should start from that fact, not from the hope that a small tweak will flip it.

### The short version

* Goal: an automated, Buffett-style stock engine that screens for great businesses, values them with an owner-earnings DCF, uses an LLM to judge moats and read filings, and eventually manages real money.
* Built: a large-cap quality screener and DCF (S&P 500), an LLM moat analyst, a small-cap deep reader, a "Partnership" engine modelled on Buffett's 1956-69 partnership (Graham-style cheap stocks plus merger "workouts"), a $100k paper fund with strict rules, and a set of survivorship-free backtests on paid Sharadar data.
* Tested: about a dozen distinct strategies, several hundred variants, on data covering 2011-2026 (free SEC XBRL) and 2016-2026 (Sharadar, delisted companies included).
* Found: every strategy matched or trailed the market after costs. The quality screen matched the S&P 500. Cheap-and-good stocks were value traps. Net-nets lost to small-cap indexes. A blinded AI analyst made +2.3%/yr against IWM's +9.9%. An 88-pattern search with a sealed test found nothing that beat SPY. Tiny stocks lost to costs. Mechanical merger arbitrage earned about zero. "Cheap cannibals" (low P/E, low debt, shrinking share count) made +12.9%/yr against SPY's +17.2%.
* Useful by-products: a kill filter that halves the rate of big losses (but also removes the big winners), and a simple "trap score" that ranks cheap stocks better than cheapness itself does.
* Decided: keep the $100k paper fund running for three years as a live experiment (it costs nothing), stop paid AI runs, and focus free nightly research on corners not yet tested: merger arbitrage bought on the announcement day, a filing-event watcher, and unlisted (OTC) companies.

## 1. The goal and how it evolved

### 1.1 The original specification (16 December 2026)

Jonathan's first message described a three-phase system:

1. **Screener.** Find businesses with durable economics using Buffett's financial tests over ten years: high return on invested capital and on equity, low debt relative to earnings, high and stable gross margin, low SG&A relative to gross profit, low capital spending relative to net income, and the "$1 test" (each dollar retained should create at least a dollar of market value).
2. **Valuation.** An owner-earnings discounted cash flow: owner earnings = net income + depreciation and amortisation - maintenance capital spending, projected forward and discounted.
3. **Moat analysis by an LLM.** Read the 10-K, judge the moat (wide, narrow, none; stable or eroding) and management (candor, capital allocation), and set the margin of safety required before buying.

Agreed tweaks: financial companies scored in a separate group; capital spending under 50% of net income to pass (under 25% ideal); survivorship bias to be named and handled. Jonathan asked that the build be done autonomously: Claude decides design questions itself.

### 1.2 How it widened

* **17 Dec:** small caps. The large-cap work showed no edge, so the engine was extended to every SEC filer, with an AI "deep read" of small-cap 10-Ks.
* **17 Dec:** the Partnership engine. Jonathan pasted a Graham-and-Dodd brief and asked for an engine run like Buffett's early partnership: "generals" (cheap stocks, often below liquidation value), "workouts" (mergers, tenders, liquidations with a set timetable) and, rarely, "controls".
* **18 Dec:** the $100k paper fund. Jonathan asked for $100k of paper money run by the engine for three years (to 20 December 2029), with a weekly email and a clear bar for moving to real money.
* **18 Dec:** paid data. Sharadar SF1 (fundamentals) and SEP (prices), 2016-2026, delisted companies included, bought for one month.
* **18-19 Dec:** constant improvement. A daily task works the improvement backlog, tests each idea on Sharadar, and proposes changes through pull requests. Rule changes are adopted only after running on paper beside the fund.
* **19 Dec:** the turn. After the blinded AI test and the pattern search both came back empty, Jonathan wrote: "If looking at bigger situations doesn't yield any advantage there's no point in the Engine." Work moved to tiny companies and odd situations, and then, after those tests also came back empty, he chose to keep the paper fund and stop paid AI runs.

## 2. Data and infrastructure

### 2.1 Data sources

| Source | What | Coverage | Cost | Limits |
|---|---|---|---|---|
| SEC EDGAR XBRL (companyfacts, frames) | Reported financial facts for every filer | ~2009 onward | Free | Custom tags missed (about 110 large companies had no gross margin); multi-class share counts wrong (Visa, Berkshire); only 7 years of history at a 2017 screen date |
| SEC EDGAR full-text filings and full index | 10-K, 10-Q, 8-K, proxies, merger filings, tender offers | 1993 onward | Free | Rate limits; large HTML files; submissions API only lists recent filings for busy filers (so the full quarterly index is used) |
| Yahoo Finance chart API | Daily prices, dividends, splits | Long history for live tickers | Free | Cannot price most delisted companies, which biases any Yahoo-only backtest towards survivors |
| Sharadar SF1 | Standardised fundamentals, as reported, with filing dates | FY2016 (from March 2016) to 2026; 9,425 companies, 3,948 delisted | ~$49 for one month (10-year plan) | Only 10 years on the monthly plan (full history is $499/yr, declined) |
| Sharadar SEP | Daily prices incl. delisted | 1997-2026, NASDAQ/NYSE/NYSE American only; 45.8M rows | Monthly plan | Essentially no OTC prices, so the unlisted "pond" cannot be backtested |
| Sharadar TICKERS, ACTIONS, DAILY | Company metadata, corporate actions, daily ratios | Same | Included | Delisted tickers get a digit suffix (NUTR1) |

Sharadar gotchas that cost time and that any follow-up must respect:

* Share counts in SF1 are restated for later splits. Market cap must be computed as the split-adjusted close times SF1 shares, not the raw close.
* To join Sharadar to SEC filings, take the CIK from the `secfilings` URL field (`CIK=(\d+)`).
* Use the `datekey` (filing date) to decide when a figure was known, never the period end.

### 2.2 Computing environment

* Code lives in a private GitHub repository. Claude works in a cloud container that is recycled (local caches are lost), with a network allowlist (SEC, Yahoo, PyPI, GitHub, a few others). GraphQL and the GitHub secrets API are blocked.
* Paid LLM runs execute in GitHub Actions, where the Anthropic API key is a repository secret. Claude dispatches them through the REST API and reads results committed back by the workflow. The cloud session itself cannot call the Anthropic API.
* Models used: Claude Haiku 5.5 for cheap triage and the kill filter; Claude Opus 5.5 for the deep read, the Partnership analyst and the bear case. Batch API pricing throughout. Every answer is archived (results/llm_archive/) so later tests can re-score old answers for free.
* Budget: Jonathan's API credit is prepaid, roughly $100 a month. December spend was about $97 before the blinded test, plus about $49 on the blinded runs. After 19 December the decision is: no more paid AI runs.

### 2.3 Costs of the main AI runs

| Run | Date | Cost |
|---|---|---|
| Small-cap deep read, trial (20 companies) | 17 Dec | $3.42 |
| Small-cap deep read, full (every small cap; Opus on top 200) | 17 Dec | ~$43 |
| Blinded small-cap deep-read backtest (8 Junes) | 17 Dec | ~$33 |
| Partnership trials | 17-18 Dec | ~$1.16 |
| Blinded Partnership backtest, first run (invalid) | 19 Dec | $28.77 |
| Blinded Partnership backtest, corrected run | 19 Dec | $20.02 |

## 3. The engine, component by component

### 3.1 Phase 1: large-cap quality screener

Universe: the 503 current S&P 500 members; 484 had enough XBRL history (432 in the main group, 52 financials). Each metric is computed for each of the last ten fiscal years. A company passes a metric if its ten-year median meets the threshold and at least 80% of years do. A metric that cannot be computed gets half credit. The $1 test uses retained earnings = net income - dividends - buybacks + issuance, against the change in market value. Financial companies (banks, insurers) are ranked separately, except Visa, Mastercard, Moody's and S&P Global, which stay in the main group.

The top of the list was what anyone would expect: KLA, Lam Research, Nvidia, Arista, Applied Materials, Garmin, Jack Henry, Visa, Vertex, Mastercard, Apple, Adobe, Texas Instruments, Paychex.

### 3.2 Phase 2: owner-earnings DCF

* Owner earnings = net income + D&A - min(capex, D&A) (maintenance capex approximated by the lesser of capex and D&A).
* Base = three-year average owner earnings.
* Growth = min(revenue CAGR, owner-earnings CAGR), clipped to 0-10%, for ten years, then 2.5% terminal growth.
* Discount rate = the higher of 10% and the 10-year Treasury yield.

In December 2026 the cheapest names relative to value were LULU, PHM, NVR and ADBE (50% below value). The method has the well-known weakness that growth of 10% gives roughly 24 times owner earnings and growth of 0% about 11 times, so the growth input decides the answer.

### 3.3 Phase 3: LLM moat and management analyst

The analyst reads 10-K excerpts and returns moat width (wide, narrow, none), moat trend (stable, eroding), management candor and capital allocation, each with quotes. Required margin of safety: 25% below value for a wide moat, 40% for narrow, plus 10 points if eroding; no moat means no buy. Every quote is checked against the filing text (all 48 checked out). In December 2026 only Adobe qualified as a buy (narrow, eroding moat, 50% below value, right at its buy line).

### 3.4 Small-cap deep read

Haiku triages every small-cap 10-K. Opus deep-reads the top 200, estimating a low, base and high value per share. Buy rule: low value at or above the price and base value at least 1.5 times the price; up to 10 slots, empty slots held in cash. From 18 December the reader also gets the latest 10-Q and 8-Ks and is told they override the 10-K. This was added after the first run picked IMXI on a $16 takeover that the buyer had already abandoned, and AIV and STRS on values that ignored liquidating distributions paid after the 10-K.

### 3.5 The Partnership engine

Modelled on Buffett's 1956-69 partnership letters.

**Generals (cheap stocks).** Candidates come from numbers: haircut net current asset value (NCAV) with cash and short-term investments at 100%, receivables at 80%, inventory at 50%, other current assets at 0%, minus all liabilities, minority interest and restricted cash. A "general" trades at or below 0.66 times haircut NCAV; a "near general" at or below 1.0 times; "hidden assets" are companies whose balance sheet or segments may hide value (land at cost, stakes, securities, NOLs). Trailing-twelve-month cash burn and two-year dilution are computed from the filings.

**Workouts (event-driven).** Found from the EDGAR index: merger proxies (DEFM14A), tender offers (SC TO-T, SC TO-I), target recommendations (SC 14D9), S-4s, spin-off Form 10s, and from 19 December plans of liquidation found in ordinary proxies. A workout is bought only if the expected annualised return is at least 12% and the net spread after a 4% round trip is at least 3%.

**Reading pipeline.**

1. Kill filter (Haiku): reads the filings and kills any company with a hard red flag (going-concern doubt, fraud, toxic financing, a related party draining value, a covenant breach), quoting the evidence.
2. Analyst (Opus): values the survivors (downside, base, upside, probability), with quotes. Ordered by a "trap score" from 19 December (section 5.7).
3. Quote check: every quote must appear in the filing.
4. Bear case (Opus): an independent read that argues only the downside. A pick is dropped if a quote from the filings breaks the downside value, or if the bear read is missing.

The kill filter and analyst are strict by design. In the December trials 0 of 5 reads passed.

### 3.6 The $100k paper fund (launch 21 December 2026)

One pool of money:

* Generals: up to 8 positions and 70% of the fund. Small-cap picks get 10% each; Partnership picks get the weight the run assigns.
* Workouts: up to 4 at 7.5% each (30%), or up to 8 and 60% while fewer than 4 generals are held.
* The rest in T-bills (BIL).
* Fills at the next close after the pick is committed to git, never before. Costs by 30-day dollar volume: 0.5%, 1% or 2% per side. No buy below $250k a day of trading or above 10% of daily volume.
* Sells: small-cap picks at their base value; Partnership generals at a conservative value or after two years; workouts at deal close; thesis breaks through a manual exits file (and a one-year ban on re-buying). Sell targets are lowered by any distribution paid while held (added 19 December).
* Benchmarks: SPY, IWM, IWC, BRK-B, BIL, and SPY-plus-cash and IWM-plus-cash mixes that hold cash in the same share the fund did each day.
* The S&P 500 quality picks (12 names chosen 16 December) are tracked as an unfunded shadow, because the backtest showed no edge.

Starting holdings: four small-cap deep-read picks (SAFE, EGAN, FRPH, BL); the rest in T-bills. Three earlier picks were dropped before launch (IMXI, AIV, STRS) for the reasons in 3.4.

### 3.7 The real-money bar

Two checkpoints, December 2028 (a 10-20% real start is allowed if every test passes) and December 2029 (the full decision). Tests: same rules for the final 12 months; beats its cash-matched style benchmark; beats SPY; at least 30 closed positions with positive expected value that survives removing the best one; fewer than 20% of closes lose more than 30% (or average winner at least 3 times the average loser); at least 50 scored value calls with over 50% hits and the downside value holding in 80%; the AI catches at least 95% of planted traps and gets share counts and net debt right in 90% of reads; the screens work as a funnel. Full text in Appendix B; the trading rules are in Appendix C.

### 3.8 How the engine learns

* A backlog of 38 ideas (Appendix B), many from outside reviews.
* A daily task works one item a night on paper using Sharadar, and sends a Sunday summary.
* A proposed rule change runs first as a "shadow sleeve" beside the fund. It replaces the live rule only at a quarterly review and only if its own out-of-sample record beats the live rule (bug fixes and better inputs go in directly, with a version note).
* No rule changes in the 12 months before a checkpoint.
* Each quarter, a larger Claude model (Fable) reviews code, rules and journal cold. It advises; it does not decide.
* A forecast scorecard tracks every value estimate against what the price did.

## 4. Testing principles

Every test below followed the same rules, and most of the mistakes in section 6 were violations caught later:

1. **Survivorship-free.** Companies that later went bankrupt, were acquired or delisted must be in the sample. Acquired companies are valued at the deal price; other delistings at half the last trade (a standard conservative assumption).
2. **Point in time.** A figure is used only after its filing date. Prices fill at the next close.
3. **Costs.** Round-trip trading costs by liquidity tier; higher (3-5% per side) for stocks below the fund's $250k/day floor.
4. **Choose on early years, test once on later years.** For any search, the rule is chosen on a training window and scored once on a sealed window.
5. **Medians and breadth, not just means.** Cheap small stocks have lottery-like returns. Means are reported but medians, hit rates and "lost more than 30%" shares are read first, along with "years ahead of the benchmark".
6. **Hindsight in AI tests.** Any model trained after the test period may remember what happened. AI backtests blind names, tickers and years, and a win is read as "encouraging", a loss as "decisive".

## 5. Every test, in order

### 5.1 Large-cap quality screen, survivorship-free (17 December)

**Question.** Did the Phase 1 screen, and the screen plus Phase 2's "25% below value" rule, beat the market?

**Method.** Rebuild the S&P 500 as it stood on four screen dates (March 2017, 2019, 2021, 2023), including later-removed members; use only filings available then; hold equal-weighted to December 2026.

| Screen date | Top 25 by screener | Rest of index | Top 50 that were 25%+ below value | SPY |
|---|---|---|---|---|
| 2017-03 | +13.1%/yr | +13.7%/yr | +14.1%/yr | +13.5%/yr |
| 2019-03 | +13.6%/yr | +13.9%/yr | +4.0%/yr | +14.0%/yr |
| 2021-03 | +9.6%/yr | +9.9%/yr | +9.0%/yr | +11.7%/yr |
| 2023-03 | +11.6%/yr | +13.2%/yr | +3.4%/yr | +16.6%/yr |

**Found.** The screen matched the index (trailing the rest of the index by 0.3-1.6 points every period). Cheap quality names were value traps: Gilead and Biogen (patent cliffs), LyondellBasell, Robert Half, homebuilders (peak cycle), Capri (fading brand). An earlier result using today's survivors had shown a 12-point edge for buying below value; it was entirely survivorship bias.

**Follow-up.** History-only trap flags (shrinking revenue, peak margin, fading ROIC) made things worse (they dropped Apple and Qualcomm in their good years). A mid-cycle (normalised) valuation helped in 3 of 4 periods with tiny samples. Scoring old 10-Ks with an AI was rejected as a test because the model knows how Gilead and Capri turned out.

### 5.2 Small-cap screens on every SEC filer, 2011-2025 (17 December)

**Method.** Formed every 30 June, held 12 months, equal weight; fundamentals from XBRL frames (all filers), at least 90 days old; Yahoo prices.

| Strategy | Per year (priced picks only) |
|---|---|
| Net-nets (market cap below NCAV) | +7.7% |
| Small quality (ROE 15%+ three years, P/E 15 or less) | +8.4% |
| Deep net-nets (below 2/3 NCAV) | -1.7% |
| Profitable net-nets | -3.8% |
| Net-nets, US-based only | +14.1% |
| Small quality, US-based only | +14.8% |
| SPY | +14.2% |
| IWM | +10.5% |
| IWC (micro caps) | +10.9% |

**Found.** No reliable edge. Today's net-nets are mostly cash-burning biotechs and Chinese-listed companies. Chinese net-nets lost money. US-only versions matched SPY but with 5-15 stocks, 59% drawdowns and survivor-flattered numbers (Yahoo cannot price many delisted names, so the true result is worse).

### 5.3 Blinded small-cap deep read, 2015-2022 (17 December, ~$33)

**Method.** Each June, the AI saw blinded 10-Ks (names, tickers and calendar years removed) for a random 250 small caps, deep-read the top 25 by triage, and picked up to 10 buys.

**Found.** The strict buy rule fired 3 times in 8 years (all one company, LGL), so the portfolio sat in cash: +1.3%/yr against IWM +6.7% and all sampled +9.4%. A looser reading (the deep read's own top 10 by buy/watch, conviction, upside) made +22.4%/yr, and all 25 deep-read names +17.3%, but names rated "avoid" also made +16.1%. So most of the apparent gap came from the cheap first-pass triage ranking, not from the AI's verdict, and the whole sample is survivor-flattered (only Yahoo-priceable names) and possibly leaked (the model may recognise companies).

### 5.4 Sharadar: does the Partnership candidate list work as a funnel? (18 December)

**Method.** Monthly screens 2017-2026 on Sharadar, survivorship-free, no AI. 12-month forward returns.

| Set | Avg names | Mean | Median | Lost >30% | Winner lift |
|---|---|---|---|---|---|
| All candidates | 296 | +18.6% | +6.2% | 24% | 1.08x |
| Strict generals (unflagged) | 2 | +11.4% | +9.4% | 35% | 1.44x |
| Hidden assets | 260 | +17.1% | +7.7% | 22% | 0.99x |
| Near generals | 36 | +28.1% | -7.0% | 40% | 1.78x |
| Universe | 2,130 | +9.5% | -1.7% | 29% | 1.00x |

The candidate list beat the universe on the median (+6.2% vs -1.7%) and was ahead in 6 of 9 years (it lagged in 2017-19). As a funnel it is reasonable.

**Mechanical fund.** Buying the strict generals mechanically, with the fund's sizes, costs and sell rules: +1.2%/yr (mostly in cash, about 2 names qualify a month) against SPY +14.1%, IWM +8.3%, IWC +7.9%, BIL +2.4%. 30 closed positions; 40% hit rate; average +26.4%; 47% of closes lost more than 30% (example: eHealth, where receivables proved worth far less than book).

### 5.5 Liquidation value that shrinks: sell early or re-target? (19 December, backlog 30)

**Question.** If a held cheap stock's haircut NCAV falls quarter by quarter (burn, dilution), should the fund sell early?

| Variant | Per year | Worst drop |
|---|---|---|
| Frozen target (live rule) | +1.2% | -45% |
| Sell if cushion falls 15% | +2.6% | |
| Sell if cushion falls 25% | +0.1% | |
| Re-target sell price to latest NCAV each quarter | +4.9% | -25% |

Across 3,728 stock-months, a shrinking cushion did not predict worse returns (shrinkers did worse in only 5 of 9 years). Conclusion: no hard sell rule; re-targeting is the best variant and was proposed as a shadow sleeve. All variants still lose badly to the indexes.

### 5.6 DCF fixes on large caps (19 December, backlog 15 and 24)

**Variants.** Subtract stock-based pay from owner earnings; mid-cycle base; cap growth for eroding moats; allow negative growth; Greenwald maintenance capex (capex minus PP&E/sales times sales growth).

**Method.** 31,411 company-months, April 2022 to December 2025, non-financial companies over $5B.

**Found.** No variant gave an edge. The cheapest fifth by any variant was ahead in only 2 of 4 years. The "all fixes" buy zone made a +10.3% median against +8.7% for the live DCF, within noise. Conclusion: the DCF is not a source of returns in large caps; its value is as a sanity check.

### 5.7 What predicts a cheap stock's next year? The trap score (19 December, backlog 26)

**Method.** 31,679 Partnership candidate-months, 2017-2025. Within each month, top fifth vs bottom fifth by each feature.

Selected results (full table in Appendix A):

| Feature | Top fifth ahead (years of 9) | Median top | Median bottom | Lost >30% top | Lost >30% bottom |
|---|---|---|---|---|---|
| Price / haircut NCAV (cheaper = top) | 5 | -5.7% | -13.0% | 27% | 38% |
| Market cap | 8 | +5.2% | -12.3% | 16% | 39% |
| Past 12-month return | 7 | +7.5% | -12.3% | 16% | 40% |
| Buyback yield | 7 | +3.8% | -1.1% | 22% | 29% |
| Two-year dilution (more = top) | 0 | -4.5% | +6.6% | 32% | 18% |
| Red-flag text (not flagged vs flagged) | | +5.9% | -3.2% | 19% | 30% |

**Trap score** = percentile rank of diluted market cap + percentile rank of (minus) two-year dilution + percentile rank of buyback yield, minus 1 if the filings carry a red-flag code. Top fifth by trap score: median +6.7%, 16% lost >30%. Bottom fifth: -8.2%, 35% lost >30%. Ahead in 8 of 9 years (9 of 9 with momentum added). Ranking by cheapness alone was ahead only 4 of 9 years.

The trap score now orders the Partnership analyst's reading queue (an input change, not a buy rule). The lesson is important: among cheap stocks, the bigger, non-diluting, buyback-paying, unflagged ones do better, and "cheaper" is not better.

### 5.8 Blinded Partnership backtest, 2017-2025 (19 December)

This was the main test of whether the AI analyst adds anything.

**Method.**

* Every 1 June 2017-2025, rebuild the Partnership candidate list on Sharadar as it stood (2,922 candidate rows).
* Per date: up to 8 workouts (newest first), up to 30 generals by trap score, and hidden assets to fill 55 reads.
* Documents: the 10-K filed before the date, plus 10-Qs and 8-Ks filed before the date, plus the event filing for workouts.
* Blinding: current and historical company names (from the EDGAR index) and tickers removed; calendar years converted to relative years (Y-1, Y-2).
* Pipeline as live: kill filter, analyst (up to 12 per date), quote check, bear case.
* Returns: 12 months, survivorship-free from Sharadar.

**First run invalid.** The workout finder was not capped at the test date, so it saw takeover filings made after each June (ENOC, TPTX, DICE, KDNY, VERV). Discovered after the run; the $28.77 run was discarded and kept only as a labelled record. See section 6.

**Corrected run ($20.02; 559 of 567 companies had documents).**

| | Per year |
|---|---|
| Engine (as live: 2 passes in 9 years, rest in T-bills) | +2.3% |
| All candidates, equal weight | +13.6% |
| IWM | +9.9% |

The analyst passed 2 of 108 reads: SBBX in 2020 (+9.1%) and VHC in 2022 (-9.8%).

**The kill filter.**

| | Reads | Median | Mean | Lost >30% |
|---|---|---|---|---|
| Killed | 268 | -5.5% | +39.6% | 32% |
| Survived | 291 | +1.3% | +15.1% | 16% |

The kill filter halves the rate of large losses and improves the median, but the killed group holds the multi-baggers (mean +39.6%). An equal-weight basket of survivors made +10.5%/yr; of killed names +27.5%/yr. In other words, the filter is a good risk filter and a bad return filter.

**Looser buy rules** (re-scored from archived answers, no extra cost): top 5 by the analyst's rank +1.3%/yr; top 5 by margin of safety +4.3%/yr. A top-10 trap-score basket with no AI made +17.5%/yr, but that is in-sample (the trap score was chosen on these years) and dominated by 2020.

**Reading.** On blinded filings the AI analyst showed no skill at picking winners among cheap stocks. Its value, if any, is in avoiding blow-ups.

### 5.9 Pattern search: what would have worked? (19 December)

Jonathan asked whether an AI could scour ten years of data and reverse-engineer what would have beaten the market.

**Method.** 22 features (value, quality, momentum, size, liquidity, dilution, buybacks, accruals, volatility and others) on a liquid universe (about 2,083 US stocks a month, $50M-$10B, price $2+, $250k+/day, no financials or real estate). Buy the top 30 each month, hold 12 months, pay costs. Train 2017-07 to 2020-12; 88 patterns tried; three finalists scored once on a sealed test 2022-01 to 2025-11.

| Strategy (sealed test) | Per year after costs | vs IWM |
|---|---|---|
| Greedy composite (it chose just "high liquidity") | +12.5% | +0.6 pts |
| Broad composite (every feature scoring 0.5+ alone) | +5.0% | -7.0 pts |
| Gradient-boosted trees (all 22 features) | -2.1% | -14.1 pts |
| Universe, equal weight, no costs | +10.0% | |
| IWM | +12.0% | |
| SPY | +17.4% | |

A textbook factor mix with directions fixed from published research (high earnings yield, high free-cash-flow yield, high gross profit / assets, high 12-1 momentum, low dilution, high buyback yield, low volatility) made +12.6% in the sealed years and +10.7% over 2017-2025 against IWM +10.9% and SPY +15.5%.

**Found.** The patterns that looked best in 2017-2020 did not persist. Machine learning overfit worst. Known factors roughly matched the small-cap index and trailed SPY by about 5 points a year. Over 2017-2026, the dominant fact is that mega-cap US tech beat everything smaller.

### 5.10 Tiny listed stocks below the liquidity floor (19 December)

**Method.** Same search on $5M-$300M companies trading $10k-$250k a day, with costs of 3% per side (at least $100k/day) or 5% per side below that.

| Strategy (sealed test) | Per year after costs |
|---|---|
| Greedy composite | -5.3% |
| Broad composite | -5.0% |
| Machine-learned | +0.8% |
| Textbook factors | +0.0% |
| Universe before costs | -3.0% |
| IWM | +12.0% |

**Found.** The tiny-stock universe itself lost money before costs over 2022-2025, and costs of 6-10% a round trip swamp any factor tilt. The "small and obscure" argument fails on listed tiny stocks in this decade.

### 5.11 Mechanical deals: merger arbitrage and spin-offs (19 December)

**Merger arbitrage.** 2,163 takeover targets found from DEFM14A and SC 14D9 filings; cash offer price parsed from the filing text. Buy at the close after the filing; hold to completion or failure.

Rule chosen on train (cash deals with a spread of 0% or more). Sealed test 2021-2025: 426 deals, median -0.2% per deal, 1.6 points behind T-bills over the same holding periods. By the time the proxy or recommendation is filed, the spread has shrunk to roughly the risk-free rate minus the occasional broken deal.

**Spin-offs.** Buy the spun-off company on its 20th trading day, hold 12 months.

| Period | Spin-offs | Median | Mean | Mean vs IWM |
|---|---|---|---|---|
| 2016-2020 | 75 | +6.8% | +14.1% | +1.7 pts |
| 2021-2025 | 67 | +3.7% | +32.2% | +27.1 pts |

The 2021-2025 mean rests on Sandisk (+1,212%); without the top three it is +5.6%. The median spin-off did not beat IWM. Spin-offs are a lottery ticket, not a reliable edge.

### 5.12 "Cheap cannibals" on large caps (19 December)

Jonathan pasted an outside AI's "Graham-inspired" six-stock basket (STLD, AAPL, PGR, NUE, AZO, BRK.B) claiming 20.7%/yr against SPY 12.3%. The names were chosen with hindsight. The rule behind it was then tested fairly:

**Rule.** P/E between 0 and 15, debt / assets below 0.35, shares outstanding down at least 2% over two years. Universe: every US company over $10B, financials included. January starts 2019-2025.

| | Per year |
|---|---|
| Rule (about 48 names qualify) | +12.9% |
| All $10B+ companies, equal weight | +14.1% |
| SPY | +17.2% |
| RSP (equal-weight S&P) | +13.1% |

The rule was ahead of SPY in 28% of months. Of the six hand-picked names, AZO, PGR and BRK.B never passed the rule; NUE and STLD passed most years; Apple only in 2019. The basket's return came from choosing names after the fact.

### 5.13 Summary of every test

| Test | Period | Best honest result | Benchmark |
|---|---|---|---|
| Large-cap quality screen | 2017-2026 | Matched rest of index | SPY +11.7% to +16.6% by period |
| Quality + 25% below DCF value | 2017-2026 | +3.4% to +14.1% | Worse than index in 3 of 4 |
| Small-cap net-nets / quality (XBRL) | 2011-2025 | +7.7% / +8.4% | SPY +14.2%, IWM +10.5% |
| Blinded small-cap deep read | 2015-2022 | +1.3% strict (+22.4% loose, survivor-flattered) | IWM +6.7% |
| Mechanical Partnership generals | 2017-2026 | +1.2% (+4.9% re-target) | IWM +8.3%, SPY +14.1% |
| DCF fixes, large caps | 2022-2025 | No edge | |
| Blinded Partnership AI analyst | 2017-2025 | +2.3% | IWM +9.9% |
| Pattern search, liquid | 2022-2025 sealed | +12.5% | IWM +12.0%, SPY +17.4% |
| Textbook factors | 2017-2025 | +10.7% | IWM +10.9%, SPY +15.5% |
| Tiny stocks | 2022-2025 sealed | +0.8% | IWM +12.0% |
| Merger arb after filing | 2021-2025 sealed | -0.2% per deal | T-bills |
| Spin-offs | 2016-2025 | Median below IWM | IWM |
| Cheap cannibals | 2019-2025 | +12.9% | SPY +17.2% |

## 6. Mistakes made, and what they teach

These are listed because a follow-up researcher will meet the same traps.

1. **Survivorship bias (Phase 2).** Testing "buy below value" on today's S&P 500 members showed a 12-point edge. Rebuilding the index as it stood removed it entirely. Rule: always rebuild the universe at the test date.
2. **Look-ahead in the event finder (blinded Partnership v1).** The function that lists recent workouts had a lower date bound but no upper bound, so on a June 2019 test date it listed deals announced later in 2019. It cost $28.77 and a day. Jonathan's instruction afterwards: audit every paid run for leaks before starting it and ask before any paid re-run. Rule: every "recent" query needs both bounds, and every backtest needs an explicit leak audit (for each input, when was it first public?).
3. **Yahoo cannot price the dead.** Any Yahoo-only backtest of small caps is survivor-flattered. The 2011-2025 small-cap results and the blinded deep read both carry this flaw. Sharadar fixes it only from 2016.
4. **Split-restated share counts.** Sharadar restates shares for later splits; using raw close times shares gives wrong market caps around splits.
5. **Closure late-binding bug (deals test).** Python lambdas defined in a loop all used the last threshold, so the sealed test saw only 4 deals. Found, fixed, re-scored from the saved file, and disclosed.
6. **Crowding in the blinded test.** Hidden-asset names with high trap scores crowded generals out of the read list; generals were given a quota.
7. **Blinding is imperfect.** Companies get renamed (BioScrip became Option Care); old names had to be stripped too. Even so, a model may recognise a business from its description. Any AI backtest over years before the model's training cutoff is a ceiling, not an estimate.
8. **Hindsight baskets.** The outside six-stock basket and, in a milder form, any rule found by searching the same years it is scored on. Rule: choose on early years, score once on later years.
9. **Means versus medians.** Several "winning" means rested on one stock (Sandisk in spin-offs, a few multi-baggers in killed names, 2020 in the trap-score basket).

## 7. Conclusions

1. **No testable edge on listed US stocks in 2016-2026.** Every approach that could be tested fairly (quality, value, deep value, AI reading, factor mixes, machine learning, tiny stocks, mechanical merger arbitrage, spin-offs, buyback-heavy value) matched or trailed the relevant index after costs, and none beat SPY. The period was dominated by US mega-cap technology; any strategy tilted away from it started behind.
2. **The AI analyst, on blinded filings, showed no stock-picking skill.** It was very strict (2 passes in 108 reads). Looser versions of its verdict did not help either.
3. **The AI is a decent risk filter.** The kill filter halved the rate of losses above 30% (16% vs 32%) and lifted the median. But it also removed the lottery tickets that make deep value work on average. Whether that trade is worth it depends on what the fund is for.
4. **Among cheap stocks, "less trashy" beats "cheaper".** Size, no dilution, buybacks, no red flags and recent momentum predicted better outcomes; extra cheapness did not. This is the most robust finding (8 of 9 years).
5. **Costs and liquidity decide the small end.** Below $250k a day, round-trip costs of 6-10% wipe out whatever tilts exist.
6. **Buffett's early results came from things no backtest here can reach:** unlisted and pink-sheet securities, control positions, negotiated deals, his own judgment and network, and a far less efficient market (1950s-60s). The remaining honest research frontier is in those corners.
7. **Practical advice given to Jonathan:** for real money, a low-cost index fund. Keep the engine as a cheap live experiment with strict rules and an honest scorecard, and judge it on the 2028-2029 checkpoints.

## 8. Current state (20 December 2026)

* **Version 1.2 of the fund rules**, in force from launch on 21 December 2026: no paid AI runs (Jonathan's choice, 19 December). The monthly Partnership AI run, the January runs and the April deep read are cancelled. The fund launches with the four small-cap picks and T-bills, and adds picks only from free sources.
* **Weekly email** every Saturday morning (Toronto) from 26 December, explaining changes since the kickoff email.
* **Daily improvement task** at $0 AI cost, focus order: (a) merger arbitrage bought on the announcement 8-K, before the proxy, (b) a free EDGAR event-watcher shadow sleeve, (c) an OTC shadow sleeve, (d) the rest of the backlog. Sunday reports only.
* **Quarterly review** with a cold Fable review.
* **Pull request #2** (all December 18-19 work) is open; it must be merged before 2 February 2027 or an old monthly paid run fires from the main branch.
* **Sharadar** data is stored as a release in the private repository (and backed up to Drive); the subscription is being cancelled.

## 9. Constraints and open questions for a reviewer

### 9.1 Constraints any suggestion must respect

* **Money:** no paid AI runs without Jonathan's explicit approval for that run; the paid budget is effectively zero now. Claude's own in-session reasoning is free, but cannot read thousands of filings.
* **Data:** Sharadar 2016-2026 only (no pre-2016, no OTC prices). SEC EDGAR full text and index for everything since 1993 (free). Yahoo for live prices. No paid data beyond what is already downloaded unless Jonathan agrees.
* **Fairness:** no edits to past picks; rule changes only via shadow sleeves and quarterly reviews; no rule changes in the last 12 months before a checkpoint; point-in-time data; sealed tests.
* **Liquidity:** the fund cannot buy below $250k/day or more than 10% of daily volume. A paper fund that ignores this would not survive contact with real money.
* **Environment:** a cloud container with a host allowlist; caches lost on recycle; paid jobs only through GitHub Actions.

### 9.2 Ideas not yet tested (backlog and beyond)

* **Announcement-day merger arbitrage** (8-K item 1.01): spreads are widest in the first days; the filing-date test was too late. Testable for free with EDGAR and Sharadar.
* **Event-watcher shadow:** a daily scan for tender offers, 13D activist filings, liquidation plans, "strategic alternatives" announcements, insider cluster buying.
* **OTC and "dark" SEC filers:** the pond Buffett fished in. Cannot be backtested here (no prices), so only a forward shadow is possible.
* **Odd-lot tenders** (holders of under 100 shares taken in full) and Dutch auctions: small dollars, high certainty.
* **Let winners run** (backlog 35): re-read and raise the target as a general nears its sell price, instead of a frozen target.
* **Poison-pill exam** (backlog 20): plant realistic traps in real filings and check the kill filter catches 95%.
* **Arithmetic audit** (backlog 21): check the AI's share counts, net debt and preferred stock on 30 random reads.
* **Walk-forward on post-cutoff filings** (backlog 25): the only clean test of an AI reader is on filings published after its training data ends.
* **Tracking rejects** (backlog 22): how did the names the kill filter rejected actually do, every six months?
* **Proxy and multi-year reading** for management quality (backlog 9, 10), competitor 10-Ks (11).
* **Re-target shadow** (backlog 30/35) from Q1 2027.

### 9.3 Questions worth a reviewer's thought

1. Is there any reason to expect an edge in the untested corners (OTC, announcement-day arbitrage, odd-lots, activist follow-on) that would survive costs and the $250k/day floor? Or does the floor itself rule out the only places an edge might live?
2. Should the kill filter be re-purposed as a pure risk overlay on an index-like small-value basket (for example, the trap-score top decile minus killed names), judged against IWM with lower drawdowns as the goal rather than higher returns?
3. Is the 2016-2026 decade simply hostile to every non-mega-cap strategy, and is a longer history (pre-2016) worth paying for to find out? Sharadar full history is $499/yr; Jonathan declined it.
4. How should an AI reader's skill be measured at all, given hindsight leakage? Is the forward paper fund the only honest instrument, and if so, is three years enough calls to learn anything (the bar asks for 50 value calls and 30 closed positions)?
5. Is there a cheaper, better use of the engine than stock picking, for example monitoring an index portfolio's holdings for blow-up risk, or generating a watch-list of special situations for a human to read?
6. The trap score works as a ranker among cheap stocks (8 of 9 years). Could a free, mechanical "trap-score small value" shadow sleeve be justified, and what would a fair out-of-sample test look like given that the score was found on 2017-2025?

## 10. Where things are in the repository

| Path | What |
|---|---|
| run_phase1.py, buffett/metrics.py, buffett/fetch.py | Phase 1 screener and SEC data access |
| run_phase2.py, buffett/valuation.py | Phase 2 owner-earnings DCF |
| run_phase3.py, buffett/analyzer.py | Phase 3 moat analyst |
| run_backtest.py | Survivorship-free S&P 500 backtest |
| run_smallcap.py | XBRL small-cap screens 2011-2025 |
| run_deepread.py, buffett/deepread.py, run_blind_backtest.py | Small-cap deep read (AI) and its blinded test |
| run_partnership.py, buffett/graham.py, buffett/events.py, buffett/partnership.py | Partnership engine: NCAV, burn, dilution, workouts, kill filter, analyst, bear case, trap score |
| buffett/quotecheck.py | Quote verification |
| run_fund.py, paper/fund/ | The $100k paper fund: config, policy, ground rules, improvement backlog, journal, letters |
| run_scorecard.py | Forecast scorecard |
| fetch_sharadar.py, .github/workflows/sharadar.yml | Sharadar downloader |
| run_sharadar_backtest.py, run_sharadar_features.py, run_sharadar_cushion.py, run_sharadar_dcf.py | Sharadar tests |
| run_blind_partnership.py | Blinded Partnership backtest |
| run_pattern_search.py | Pattern search (liquid and tiny) |
| run_deals_backtest.py | Merger arbitrage and spin-offs |
| run_cannibals.py | Cheap cannibals |
| results/*.md | Every result file (reproduced in Appendix A) |
| results/llm_archive/ | Every AI answer |
| .github/workflows/deepread.yml, fund.yml | Paid runs (manual only now) and the weekly fund mark |
