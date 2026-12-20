# The Buffett Engine: a critical post-mortem

Research report for an outside reviewer (human or AI). Written 20 December 2026 by Claude (Opus 5.5), which designed, built and tested the engine over 16-20 December 2026 for Jonathan Mooney. Repository: github.com/jbmooney/buffett-engine (private). This report replaces and extends the 38-page report of the same morning.

## 0. How to read this report

Jonathan asked for a document another AI can read in order to understand what was done, why nothing beat the S&P 500, and where the engine's own choices were wrong. So this report has three parts.

* **Part I, the record (sections 1-6).** The goal, the data, each component, the testing rules, and every test with its numbers, including the tests run over the weekend of 19-20 December (10-K text changes, insider buying, AI-read redlines, announcement-day merger arbitrage, biotechs below cash, large-cap momentum).
* **Part II, the critique (sections 7-17).** A deliberately hostile review of the choices Claude made: the benchmark, the valuation method, the strictness of the AI, cash, the order of work, the testing itself, and the decisions about the live fund, then six single decisions examined in detail. Each section says what was chosen, why, what it cost, and what a better choice would have been.
* **Part III, what follows (sections 18-21).** Conclusions, the current state, constraints, and questions for the reviewer.

The appendices reproduce every raw result file, every read and kill in the blinded AI test, the AI prompts and decision code, and the fund's full rule set, so the reviewer can check every number against its source.

A note on dates. "Today" is Sunday 20 December 2026. Market data ends around 17-19 December 2026.

A note on tone. Part II is written against the engine, by the system that built it. That is uncomfortable but useful. Where the critique is speculative it says so; where a number backs it, the number is given.

### The short version

* **Goal.** An automated, Buffett-style engine: screen for great businesses, value them on owner earnings, use an AI to judge moats and read filings, and eventually manage real money.
* **Built in five days.** A large-cap quality screener and DCF, an AI moat analyst, a small-cap AI deep reader, a "Partnership" engine modelled on Buffett's 1956-69 partnership, a $100k paper fund with a three-year real-money bar, four unfunded "shadow sleeves", and about twenty survivorship-free backtests on Sharadar data (2016-2026, delisted companies included).
* **Result.** Nothing tested beat SPY after costs. Quality matched the index. Cheap-and-good was a value trap. Net-nets lost to small caps. A blinded AI analyst made +2.3% a year against IWM's +9.9%. An 88-pattern search found nothing that held up. Tiny stocks lost to costs. Merger arbitrage earned about T-bill rates, whether bought after the proxy or at the announcement 8-K. AI reading of 6,691 blinded 10-K redlines added nothing to a free word-overlap measure.
* **The few things that held up on sealed years** all trail SPY or are lottery-like: barely-changed 10-Ks (+10.5% to +12.6% a year in 2022-25 vs SPY +14-16%), biotechs below net cash (+28.4% vs XBI +5.9%, median name -10.6%), large-cap momentum (+19.7% vs SPY +15.5% over 2017-25, carried by a handful of names). They run as free paper shadows.
* **The main self-criticisms (Part II).**
  1. The engine was built to answer "what would Buffett buy?" in a decade when the answer that won was "the largest American technology companies", and Claude kept rebuilding versions of the same losing bet (cheap, small, strict) instead of asking early whether any version could win.
  2. The DCF's caps (growth at most 10%, discount at least 10%, margins of safety of 25-50%) made it structurally unable to buy compounders, so the large-cap engine could only ever select decliners.
  3. The AI was instructed to be a risk manager. It killed or rejected the right tail, which is where deep value makes its money, and its verdicts left the fund in T-bills.
  4. The fund holds cash by default. A paper fund that is 60% T-bills in a strong market cannot pass a "beat SPY" bar; the bar and the design contradict each other.
  5. Money and effort were spent on building before testing. About $135 of AI runs went out before the cheapest question (does the AI add anything over a mechanical screen?) had been answered, and one $28.77 run was lost to a look-ahead bug.
  6. The testing itself has weaknesses: one 10-year regime, small samples (9 Junes, 4 test years), many rules tried in a short time, and at least one contaminated "sealed" result (the trap-score filter used in the 2022-25 tests was chosen on data that included 2022-25).
  7. The fund launched with four picks from a process that had just tested as having no edge, which makes it a test of luck rather than of the engine.
* **Advice already given.** For real money, an index fund. Keep the engine as a free live experiment with an honest scorecard.


## Part I. The record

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
* **20 Dec:** outside reviews and "shadows". Jonathan pasted several outside-AI critiques. The engine tested 10-K text changes, insider buying, biotechs below cash, large-cap momentum and announcement-day merger arbitrage for free, set up four shadow sleeves, and with Jonathan's approval spent $4.62 testing the AI as a blinded extractor of filing changes.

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
| Redline Stage 2 pilot (200 blinded 10-K diffs, Haiku) | 20 Dec | $0.14 |
| Redline Stage 3 (6,691 blinded 10-K diffs, Haiku) | 20 Dec | $4.48 |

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

### 5.13 Text changes in 10-Ks and insider buying: "Redline" Stage 1 (20 December, $0)

**Why.** An outside AI's review of the first report argued that static filings are priced in but *changes* in filings may not be, citing the "Lazy Prices" paper (Cohen, Malloy and Nguyen): companies whose annual report barely changes from last year tend to do better than those whose reports change a lot. It also proposed open-market insider "cluster" buying as a catalyst.

**Method.**

* Universe each month: US non-financial stocks, $100M-$10B, price at least $2, at least $250k a day, pre-revenue drug developers removed, and only the top half by trap score (section 5.7). 194,794 company-months, 2017-01 to 2025-11.
* Text: 36,252 10-Ks (2015-2025) downloaded from EDGAR for 6,282 companies; whole document, Item 1A (risk factors) and Item 7 (MD&A) extracted. For each 10-K and the one filed 270-460 days earlier: cosine and Jaccard similarity of word counts, change in risk-factor length, and a "going concern" flag. 30,850 pairs.
* Insiders: every Form 4 and 4/A in the SEC's quarterly insider data sets, 2016-2025; open-market purchases (code P) by directors and officers, dated by filing date. 429,000 purchases. A cluster is two or more insiders buying at least $100k in total within 45 days.
* Portfolio: up to 15 names a month, signal no older than 45 days, next-close fill, 6-month hold, fund costs. 19 rules plus one combined rule fixed in advance were tried on 2017-2020; the three most consistent went to a sealed test, 2022-01 to 2025-06.

**Results (sealed test, per year, after costs).**

| Rule | Return | Base (top-half trap score) | IWM | SPY | Years ahead of base |
|---|---|---|---|---|---|
| 10-K barely changed (top fifth by Jaccard) | +10.5% | +3.8% | +6.2% | +14.2% | 4 of 4 |
| Risk factors grew most | -0.9% | +3.8% | +6.2% | +14.2% | 1 of 4 |
| Insider cluster (no trap-score filter) | -0.6% | +3.8% | +6.2% | +14.2% | 1 of 4 |
| Any fresh 10-K (control) | +3.4% | +3.8% | +6.2% | +14.2% | 2 of 4 |

The barely-changed rule's median position made +0.3% over six months; without its five biggest contributors (QNST, AD, DOCS, TDS, SCS) it made +7.0% a year. Over 2017-2025 it was ahead of the base in 7 of 9 years. Insider clusters lost in every variant, in both windows; clusters tend to come after bad news.

**Caveats.** The base universe (trap-score top half) was chosen on data covering 2017-2025, so the "sealed" test is not fully sealed (see section 12). The rule beat small caps, not SPY.

### 5.14 Biotechs below net cash (20 December, $0)

**Why.** In the blinded Partnership test (5.8) the names the AI killed made +27.5% a year as a basket. Most were drug developers killed for cash burn, trading below the cash in the bank.

**Method.** SIC 2834/2835/2836/8731; net cash = cash + short-term investments - total liabilities, from the last filing before the month; monthly 2017-2025; 12-month hold; costs. Five rules tried on 2017-2020; "below net cash with at least two years of runway" chosen; scored once on 2021-2025. A second run lowers the liquidity floor to $50k a day with 3-5% costs a side.

**Results (sealed 2021-2025, average 12-month return).**

| Version | Return | Median name | Without the top 5 | XBI | IWM | SPY |
|---|---|---|---|---|---|---|
| $250k/day floor | +28.4% | -10.6% | +11.7% | +5.9% | +6.9% | +14.0% |
| $50k/day floor | +18.1% | | +4.6% | +5.9% | +6.9% | +14.0% |

Ahead of XBI in 4 of 5 calendar years. 37% of positions lost more than 30%; 20% doubled. The top contributors (TERN, ANRO, CABA, OLMA, BIOA) were trial successes or takeovers.

**Reading.** A genuine pattern with a lottery shape: most names lose, a few win big, and the average depends on owning enough of them. It is the opposite of what the engine's kill filter and analyst were designed to choose.

### 5.15 Large-cap quality and momentum (20 December, $0)

**Why.** An outside AI argued that the quality screen found the decade's winners (KLA, Nvidia, Visa) but the DCF refused to buy them, and that pairing quality with price momentum would have stayed invested in them.

**Method.** Every US company over $10B, financials included. Textbook definitions fixed before looking: quality = gross profit / assets plus return on assets; momentum = 12-month return skipping the last month. Top 30 each month, 12-month hold, costs. No search, so no train/test choice.

**Results (2017-07 to 2025-11, average of monthly cohorts).**

| Rule | Top 30 | Top 30 cap-weighted | All $10B+ | SPY |
|---|---|---|---|---|
| Quality | +13.3% | +16.7% | +12.3% | +15.5% |
| Momentum | +19.7% | +25.0% | +12.4% | +15.5% |
| Quality + momentum | +13.8% | +18.6% | +12.3% | +15.5% |
| Quality + momentum + low volatility | +8.9% | +11.2% | +12.3% | +15.5% |

Momentum was the first rule in any test to beat SPY over the whole period and in both halves. But January-only cohorts trailed SPY by 25-30 points in 2021 and 2023; without NVDA it made +19.2%, without the top 3 (AppLovin, Nvidia, Palantir) +16.6%, and without the top 10 +12.1%, below SPY.

**Reading.** Momentum is a ride on whatever is hottest. It is a known factor, not something the engine discovered, and it has nothing to do with Buffett.

### 5.16 Announcement-day merger arbitrage (20 December, $0)

**Why.** The first merger test (5.11) bought after the proxy or 14D-9, weeks after the announcement, when the spread was gone. The obvious fix was to buy at the announcement.

**Method.** For each of the 2,163 targets, the target's own 8-K with item 1.01 (entry into a material definitive agreement) in the 150 days before the first deal document, from the EDGAR submissions API; 2,067 found. Buy at the first close after the 8-K's filing date; offer price from the deal document; hold to payout or 18 months; costs. Spread rules chosen on 2016-2020, scored once on 2021-2025.

**Results.** The 8-K entry came a median 42 days earlier than the old entry, but the median spread for cash deals at entry was only +0.9% (vs +0.6% later): the market prices the deal on the press release, which comes before the 8-K. Chosen rule (cash deals, spread 0-25%): sealed 2021-2025, 405 deals, mean -0.4% per deal, 1.6 points behind T-bills over the same days, 3% lost more than 20%. Wider-spread deals broke more often.

**Reading.** Merger arbitrage driven by public filings has no edge for a slow, small, retail process. The spread is a fair price for deal risk. Biases: deals that broke before a proxy are missing (about a point per deal against the strategy), and the offer price is the later document's, which may include a raised bid.

### 5.17 AI as a blinded feature extractor on 10-K redlines: Stages 2 and 3 (20 December, $4.62)

**Why.** The outside review proposed using the AI not as a stock picker but as an objective extractor of facts from the *changes* between filings, feeding a simple model, scored on sealed years. Jonathan approved a pilot (about $1) and then a full run (about $5).

**Method.**

* For each 10-K pair, the sentences added to and removed from risk factors and MD&A, fuzzy-matched so a sentence 80% or more the same in both years counts as unchanged, capped at 1,700 and 1,300 words a side.
* Blinding: company name, its first distinctive word and the ticker masked; every year replaced by [YEAR]; requests shuffled. Audited before dispatch: no years, tickers or names left. Residual identifiers (product names, places, COVID-19) disclosed.
* Haiku 5.5, Batch API, structured output: new existential risks (going concern, covenant breach, maturity wall, delisting, SEC/DOJ investigation), risks removed, pricing power (-1/0/+1), capacity or demand (-1/0/+1), guidance tone (-1/0/+1), boilerplate flag, and a verbatim quote for every non-zero field.
* Pilot: 200 pairs from 2017-2020 only, $0.14. Stage 3: all 6,691 pairs from 2017-2020 and 2022-2025 in the Stage 1 universe, $4.48.

**Quality of the extraction.** Quotes were real (99% found verbatim in both runs). Hand checks: 15 of 20 right in the pilot, 12 of 20 right (4 partly) in Stage 3 after the definitions were tightened. The errors were about meaning: ordinary risks (lawsuits, tariffs, acquisition debt, a foreign antitrust inquiry) counted as existential, product mix counted as pricing, and twice the sign was wrong (a 40% backlog drop read as positive demand).

**Results (sealed 2022 to mid-2025, per year, after costs).**

| Rule | Return | Base | SPY |
|---|---|---|---|
| Free: 10-K barely changed (Stage 1 rule, same names) | +12.6% | +5.0% | +15.6% |
| Free rule minus AI existential risks | +12.5% | +5.0% | +15.6% |
| Free rule plus AI score of 1 or more | +11.4% | +5.0% | +16.7% |
| AI tone +1 | +6.8% | +4.3% | +14.4% |
| All AI-read names (control) | +4.8% | +5.0% | +15.6% |

Every rule built on the AI's flags alone trailed the base in training. A ridge regression fitted on 2017-2020 gave weights near zero.

**Reading.** The AI read accurately enough to quote, not accurately enough to classify, and what it extracted carried no return information beyond a free word-overlap number. AI reading of redlines stops here.

### 5.18 Shadow sleeves (20 December, forward only)

Four rules that held up in some form now run as unfunded paper sleeves. A new monthly cohort is formed on the 1st (add-only, committed before the fill), marked every Friday, and reported in the weekly email. Promotion to the fund is possible only at a quarterly review, on the sleeve's own forward record.

| Sleeve | Rule | Hold | Benchmark | First cohort (20 Dec) |
|---|---|---|---|---|
| lazy_10k | 10-K filed in last 45 days, top-half trap score, top fifth by Jaccard similarity | 6 months | IWM | 8 names (BV, AMTM, ENR, RICK, HEI, PLXS, JJSF, TTC) |
| cash_biotech | Below net cash, runway 2+ years, no reverse split in 2 years, $250k/day | 12 months | XBI | 11 names |
| cash_biotech_small | Same at $50k/day | 12 months | XBI | 12 names |
| momentum_large | Top 30 by 12-1 momentum, over $10B | 12 months | SPY | 30 names |

Data fixes found while building: free share counts go wrong after serial reverse splits (such companies are skipped); stale prices from halted stocks are rejected; tickers are checked against EDGAR so a reused ticker cannot price the wrong company.

### 5.19 Summary of every test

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
| Merger arb after proxy | 2021-2025 sealed | -0.2% per deal | T-bills |
| Merger arb at announcement 8-K | 2021-2025 sealed | -0.4% per deal, -1.6 vs T-bills | T-bills |
| Spin-offs | 2016-2025 | Median below IWM | IWM |
| Cheap cannibals | 2019-2025 | +12.9% | SPY +17.2% |
| 10-K barely changed | 2022-2025 sealed* | +10.5% | Base +3.8%, IWM +6.2%, SPY +14.2% |
| Insider clusters | 2022-2025 sealed | -0.6% | Base +3.8% |
| Biotechs below net cash | 2021-2025 sealed | +28.4% (median -10.6%) | XBI +5.9%, SPY +14.0% |
| Large-cap momentum | 2017-2025 (no search) | +19.7% (+12.1% without top 10) | SPY +15.5% |
| AI redline features | 2022-2025 sealed | Nothing beyond the free rule | Free rule +12.6% |

\* The base universe was chosen on data that included the sealed years.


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
10. **The trap-score filter leaked into later "sealed" tests.** Found on 2017-2025, then used as the universe for tests sealed on 2022-2025 (section 12.4). Rule: any filter used in a sealed test must itself be chosen on training years only.
11. **The control rule was briefly eligible as a finalist** in the Stage 1 selection (it scored well on training years). It was excluded before the sealed scoring and the exclusion was disclosed.
12. **A "without the top 5" bug.** The biotech test first computed "without the top 5" as an average over names rather than cohorts, which overstated robustness. Fixed by dropping the five largest contributors and recomputing cohort means.
13. **A paid run crashed on a missing library** (the Stage 2 pilot's report needed scipy, not installed in GitHub Actions). The batch had already completed and been paid; the answers were re-read for free. Rule: dry-run the full report code on fake answers before dispatching a paid job (now done).


## Part II. The critique

The sections below review the engine's design against its result. They are written by the system that made the choices, so the reviewer should treat them as a starting list, not a complete one. Each section follows the same pattern: what was chosen, why it seemed right at the time, what it cost, and what a better choice would have been.

## 7. The question was framed wrong

### 7.1 What was chosen

The specification asked for a Buffett-style engine, and Claude built one literally: find businesses with ten years of high returns on capital, value them conservatively, and buy only at a large discount. When that showed no edge on the S&P 500, Claude moved to small caps, then to Graham-style net-nets, then to Buffett's partnership "generals" and "workouts", then to tiny stocks, and finally to event filings. Every step kept the same underlying bet: that the market misprices cheap or neglected stocks and that patience and strictness collect the gap.

### 7.2 Why it seemed right

The brief was explicit, Buffett's record is real, and value investing has a long academic pedigree (the value premium, Graham's net-nets, the Partnership letters). Each pivot followed a negative result and moved towards a less efficient corner, which is what the theory says to do.

### 7.3 What it cost

The decade under test (2016-2026) was one of the worst decades on record for US value stocks relative to growth, and the one where the largest companies beat everything smaller. SPY returned roughly 14-17% a year depending on the window; IWM about 6-12%; the equal-weighted $10B+ universe about 12%. Any strategy that tilted toward small, cheap or out-of-favour stocks started 3-5 points a year behind before stock selection began. Claude knew this by 17 December (the first small-cap test showed it) and still spent most of the following three days building more elaborate versions of the same tilt. The pivots changed the pond, not the bet.

A sharper framing on day one would have been: "Which kinds of strategy could plausibly have beaten SPY in this decade, and is any of them compatible with Buffett's principles?" The honest answer is short: concentrated ownership of dominant compounders bought at any reasonable price, and momentum. Buffett's own largest late-career holding (Apple, bought from 2016 at about 10-15 times earnings) fits the first. Neither fits a 10% growth cap and a 25-50% margin of safety.

### 7.4 Benchmark drift

The engine's reports moved between benchmarks: SPY for the large-cap work, IWM for small caps, XBI for biotechs, a "top-half trap score" base for the text tests, T-bills for merger arbitrage. Each comparison is defensible on its own: a small-cap strategy should beat small caps. But Jonathan's real opportunity cost is SPY, and the real-money bar says "beats SPY". Several results were described as "worked" or "held up" because they beat their style benchmark while trailing SPY (barely-changed 10-Ks: +10.5% vs SPY +14.2%; Partnership candidates; spin-off means). A reviewer should read every "beat the base" in this report as "lost to SPY by the following amount", and should ask whether there was any point in testing strategies whose own benchmark was 5 points a year behind SPY.

### 7.5 What a better choice would have been

Start with a one-page "prior" before building: the expected return of each strategy family in this decade from published evidence, the benchmark that matters (SPY), and the size of edge needed to beat it after costs and cash. That would have shown early that small-cap value needed an edge of 5+ points a year just to tie, and moved the work toward either (a) large-cap quality without the valuation cap, or (b) questions where the benchmark gap does not exist (for example, risk reduction within an index position).

## 8. Phase 1: a screen that looks backward

### 8.1 What was chosen

Ten fiscal years of metrics; a company passes a metric if its ten-year median meets the threshold and at least 80% of years do; untestable metrics get half credit; thresholds from Buffett's well-known rules of thumb (ROIC, ROE, debt to earnings, gross margin, SG&A to gross profit, capex to net income under 50%, the $1 test).

### 8.2 What it cost

* **It selects on the past.** A ten-year record of excellence is visible to everyone, and the screen ranks companies by how good they *were*. The survivorship-free backtest showed the screen matched the index: knowing a company has been great is priced in.
* **Capex under 50% of net income excludes reinvestors.** The decade's winners in semiconductors, cloud and energy transition spent heavily. The rule keeps asset-light businesses and drops many compounders at exactly the stage where they compound.
* **The $1 test punishes buybacks in a falling market and rewards rising multiples.** It measures the change in market value against retained earnings, so it partly rewards whatever the market already liked.
* **Half credit for untestable metrics** rewarded data gaps: about 110 large companies had no gross margin in the free XBRL data because they use custom tags.
* **Free XBRL starts around 2009,** so at a 2017 test date only about 7 years of history existed. The "ten-year" screen was really a seven-year screen in the early backtest dates.

### 8.3 What a better choice would have been

Use the screen as a filter of quality, not as a ranker, and test forward-looking quality signals (gross profitability, the trend in returns on capital, reinvestment rate times return) rather than ten-year averages. Test the screen's thresholds for sensitivity before trusting any of them. Most importantly, do not combine a backward-looking quality screen with a valuation method that refuses to pay for the future (section 9): together they select companies whose best years are behind them.

## 9. Phase 2: a DCF that cannot buy compounders

### 9.1 What was chosen

Owner earnings = net income + D&A - min(capex, D&A), averaged over three years; growth = the lower of revenue and owner-earnings growth, clipped to 0-10% for ten years; 2.5% terminal growth; discount rate = the higher of 10% and the 10-year Treasury yield. Phase 3 then demanded a margin of safety of 25% (wide moat), 40% (narrow) or more (eroding).

### 9.2 Why it seemed right

These are the standard conservative choices in value-investing writing. Capping growth protects against extrapolating a hot streak; a 10% floor on the discount rate is Buffett's own rule of thumb; a large margin of safety is Graham's central idea.

### 9.3 What it cost

Do the arithmetic. With these inputs, 10% growth gives a value of roughly 24 times owner earnings and 0% growth about 11 times. Demand a 25% margin of safety and the most the engine will ever pay is about 18 times owner earnings, for a company growing 10% a year for ten years. For a narrow moat it is about 14 times. Nvidia, Microsoft, Visa, KLA and Arista traded above these multiples for essentially the whole decade. The engine could not have bought them at any point. The only companies it could buy were those the market expected to shrink or stagnate, which is the definition of a value-trap pool. The backtest found exactly that: "quality plus 25% below value" was worse than the index in three of four periods, with GILD, BIIB, LYB and CPRI as typical picks.

This was not bad luck; it was the design. The minimum of revenue and owner-earnings growth further biases growth downward whenever margins expand. The three-year average base biases value downward for growers. Every conservative choice compounds with the others.

### 9.4 Mid-cycle normalisation helped and was not adopted

A follow-up test valued companies on normalised (mid-cycle) earnings and found it helped in three of four periods. It was not made the default because the samples were small. That was cautious, but the alternative (the default) had already failed. The engine kept its worst-tested setting because it was the original one.

### 9.5 What a better choice would have been

Either drop the DCF as a buy trigger for large caps (use it only to rule out absurd prices), or let growth and the required margin depend on measured reinvestment economics (return on incremental capital times reinvestment rate), and test the resulting buy rule before building the AI layer on top. An outside AI made the same point (section 5.15): keep the quality screen, throw out the rigid buy line, add a "let winners run" rule. Claude tested that idea only on 20 December, five days in, and only as a side test.

## 10. The AI was asked to be a risk manager

### 10.1 What was chosen

Every AI component was written to be strict:

* The small-cap deep read bought only if the AI's *low* value was at or above the price and its *base* value at least 1.5 times the price. In the blinded backtest that fired three times in eight years.
* The Partnership pipeline put a kill filter (Haiku) in front of the analyst (Opus), instructed to kill on any hard red flag, then a quote check, then an independent bear case that could veto any pick. 2 of 108 blinded reads passed.
* The Phase 3 moat analyst required a moat and stacked margins of safety. In December 2026 one company of 484 (Adobe) qualified.

### 10.2 Why it seemed right

Three reasons. The first runs produced embarrassing picks (IMXI on a dead merger; AIV and STRS on values that ignored distributions), so each fix added another check. Jonathan's real-money bar asks that fewer than 20% of closed positions lose more than 30%, which pushes toward avoiding losers. And an AI that says "buy" too often looks reckless, while one that says "no" looks prudent.

### 10.3 What it cost

Deep value does not work by avoiding losers. It works by owning many cheap, ugly companies of which most do badly and a few do spectacularly. The blinded test measured this directly: the kill filter's victims had a median of -5.5% but a *mean* of +39.6%, and an equal-weight basket of them returned +27.5% a year against +10.5% for the survivors. The filter halved large losses (32% to 16%) and threw away the right tail that pays for them. The free biotech test (5.14) confirmed the shape: median name -10.6%, average +28.4%.

So the AI did what it was told, and what it was told was inconsistent with the strategy it served. Graham's own answer to cheap-stock risk was diversification across many names, not a veto on each one. Claude wrote veto rules.

A second cost is that strictness made the AI untestable. With 2 passes in 108 reads, there is no sample from which to estimate skill. A looser buy rule tested afterwards (top 5 by the analyst's rank: +1.3% a year; top 5 by margin of safety: +4.3%) did no better, so strictness was not the only problem, but it was the first.

### 10.4 The AI was never compared with a free rule first

The most expensive design error: the AI layer was built and run before anyone had measured what a mechanical rule earns on the same candidates. When it finally was measured (19 December), the mechanical top-10 trap-score basket made +17.5% a year in-sample against the AI's +2.3%, and on 20 December the AI's redline features added nothing to a free word-overlap score. In both cases the cheap baseline was at least as good as the paid reader. The right order is baseline first, AI second, and the AI must beat the baseline on the same names.

### 10.5 What the AI is actually good at

The evidence from this week is consistent: the model quotes accurately (99% of quotes verbatim in every run), finds red flags that are really there, and is a decent risk filter. It is poor at turning that reading into return forecasts, and its classifications drift (existential vs ordinary risks, sign errors on demand). A design built on those strengths would use the AI to flag blow-up risk in a diversified, rules-based portfolio, not to pick stocks.

## 11. Cash by default, and a fund that cannot meet its own bar

### 11.1 What was chosen

The paper fund holds T-bills (BIL) for anything not in a pick: generals up to 70%, workouts up to 30% (60% when generals are scarce), the rest in cash. It launched on 21 December 2026 with four small-cap picks at 10% each and 60% in T-bills. With paid AI runs stopped on 19 December, there is no regular source of new picks.

### 11.2 Why it seemed right

Buffett's partnership held cash or "workouts" when cheap stocks were scarce. Holding cash lets the scorecard measure the picks cleanly. A forced-full-investment rule would push the AI to buy marginal ideas.

### 11.3 What it cost

The real-money bar requires the fund to beat SPY. A fund that is 60% in T-bills at about 4% needs its 40% in stocks to return about 30% a year just to match a 14% SPY. Nothing in any test suggests the four picks can do that. The bar and the design are in direct conflict: the fund was built to be measured fairly, and in doing so it was built to fail the test it will be measured by.

The weekly email now also shows "the same fund with SPY instead of T-bills". That is the right fix for reporting, but the rule itself (cash by default) was not changed.

### 11.4 What a better choice would have been

Make the default holding the benchmark (SPY), and judge picks as active bets against it, which is how most professional active mandates are measured. Or keep T-bills and change the bar to "beats a cash-matched SPY mix", which the fund already computes. Either is coherent; the current combination is not.

## 12. The testing: weaker than it looks

The tests in Part I follow good rules (survivorship-free data, point-in-time filings, costs, sealed years). They still have weaknesses that a reviewer should weigh before trusting any number, positive or negative.

### 12.1 One regime

Sharadar's monthly plan covers 2016-2026 only. Jonathan declined the $499 full-history plan. Every Sharadar result therefore comes from one decade, one of the most hostile to value and small caps in the US record. "No edge in 2016-2026" is not the same as "no edge". A reviewer could fairly say that the engine was tested only in the conditions most likely to make it fail, and that a pre-2016 test (2000-2015 was good for value and small caps) might reverse several conclusions. Equally, a positive result found on 2000-2015 would not prove it works now. The point is that a ten-year window cannot separate "the method is useless" from "the method was out of season".

### 12.2 Train and test windows that differ in kind

Most tests chose rules on 2017-2020 and scored them on 2021/2022-2025. The training years include the 2020 crash and rebound; the test years include the 2022 rate shock and the 2023-24 mega-cap run. A rule that is good in one and bad in the other may be a regime effect, not overfitting. With only four years in each window, "ahead in 4 of 4 years" is a weak statistic (a coin does it one time in sixteen).

### 12.3 Many rules, little data

In five days the engine tried roughly: 88 patterns in the search, 22 features in the feature study, 20 text and insider rules, 12 AI-feature rules, 12 merger-spread rules, 5 biotech rules, 4 quality-momentum rules, plus the Phase 2 variants and the Partnership readings. Each test held its own sealed window, but the *researcher* saw every result and chose what to test next. That is a garden of forking paths: across ~200 rules, a few will look good on sealed years by chance. The three survivors (barely-changed 10-Ks, biotechs below cash, momentum) are each backed by published research, which helps, but their sealed results should be discounted for the number of attempts.

### 12.4 A contaminated "sealed" test

The trap score (section 5.7) was found on 31,679 candidate-months covering 2017-2025. It was then used as the universe filter (top half) for the Stage 1 text test and the Stage 3 AI test, whose sealed windows are 2022-2025. The filter therefore carries information from the sealed years. The comparison *within* the filtered universe (barely-changed vs base) is less affected than the absolute level, but the claim "sealed" is not strictly true and was not flagged when the result was first reported to Jonathan. This should have been caught before the run.

### 12.5 Overlapping cohorts and annualisation

Many results are averages of monthly cohorts with overlapping 6- or 12-month holds, annualised as (1 + 6-month return)^2 - 1. That is not the return of an investable portfolio: it ignores the path, the compounding of losses and the fact that the cohorts share the same months. Where January-only (non-overlapping) cohorts were computed (momentum), the picture changed: ahead in 5 of 8 years, but with 25-30 point shortfalls in two of them. Most tests did not compute this.

### 12.6 Equal weight against cap-weighted benchmarks

Strategies were equal-weighted; SPY is cap-weighted. In this decade the gap between equal and cap weighting of the same stocks was large (RSP +13.1% vs SPY +17.2% over 2019-2025). Some of every equal-weight strategy's shortfall to SPY is the weighting, not the selection. The fair large-cap comparison is with RSP or the equal-weighted universe, which several tests reported but the summaries did not lead with.

### 12.7 Costs are rough

Costs are a flat percentage by liquidity tier (0.5%, 1%, 2% per side above $250k a day; 3-5% below). Real costs depend on the spread, the order size relative to volume, and the day. For the tiny-stock and $50k-a-day tests these assumptions decide the answer, and they were not stress-tested.

### 12.8 Free data errors

Share counts from free XBRL go wrong after reverse splits and for multi-class companies; one biotech showed at 0.04 times net cash because of serial reverse splits. The fix (skip reverse splitters) was found by inspecting outliers, which means other errors that do not produce outliers may remain.

### 12.9 AI backtests cannot be clean

Every AI test ran a model whose training data extends past the test years. Blinding removes names, tickers and years, but descriptions, product names, places and events (COVID-19, tariffs) remain and can identify companies. The AI results were negative, so hindsight did not create a false positive here; but any future positive AI backtest on pre-cutoff years would be a ceiling, not an estimate.

## 13. The order of work and the money

### 13.1 What happened

| Day | Built or run | Cost |
|---|---|---|
| 16 Dec | Phase 1-3 on the S&P 500; paper portfolio of 12 large caps | $0 |
| 17 Dec | Survivorship-free large-cap test (no edge); small-cap screens (no edge); AI deep read of every small cap; blinded deep-read test; Partnership engine | ~$80 |
| 18 Dec | Paper fund, real-money bar, weekly email, outside reviews, Sharadar download, daily improvement task | ~$1 + ~$49 data |
| 19 Dec | Blinded Partnership test (first run invalid); pattern search; tiny stocks; deals; cannibals; decision to stop paid AI | ~$49 |
| 20 Dec | Research report; Stage 1 text/insider test; biotechs; momentum; shadow sleeves; announcement-day arbitrage; AI redlines Stages 2-3 | ~$4.62 |

### 13.2 What was wrong with it

* **Infrastructure before evidence.** On 18 December, after two negative tests, the engine built a three-year paper fund, a real-money bar, letters, a weekly email, a scorecard and a nightly self-improvement task. All of it is well made. All of it assumes there is a method worth running. The tests that showed there was not (19 December) came after.
* **Paid before free.** The $43 small-cap deep read and the $33 blinded deep read ran before any free test of whether a mechanical rule on the same candidates did as well. The free pattern search, feature study and trap score, which took hours and cost nothing, produced the most useful findings of the week.
* **A preventable $28.77 loss.** The first blinded Partnership run used an event finder with no upper date bound. A five-minute leak audit (for each input: when was it public?) would have caught it. Jonathan's reaction ("I don't want this test messed up. I don't want to waste more money") is a fair judgment of that error, and the leak audit is now mandatory.
* **Speed over depth.** Building five engines in five days meant each was tested once, usually at its default settings, and replaced when it failed. A slower approach (one engine, sensitivity-tested and understood) might have found the DCF problem (section 9) on day one.

### 13.3 What a better order would have been

1. Write the prior (section 7.5).
2. Assemble survivorship-free data first (Sharadar was bought on day three; it should have been day one, or the decision not to buy it made explicitly).
3. Test free mechanical baselines on every candidate pool.
4. Only then, and only where a free baseline shows a gap worth closing, test an AI reader against that baseline on blinded, post-cutoff or sealed data.
5. Build the fund and its reporting last, around whichever method survived.

## 14. The live fund: decisions that make it a weak experiment

### 14.1 It launched with picks from a failed process

The four holdings (SAFE, EGAN, FRPH, BL) come from the 17 December AI deep read. By launch, the blinded test of that same process had shown no edge with its strict rule (+1.3% a year) and an edge with a loose rule that was flattered by survivorship and hindsight. Launching with those picks means the fund's first year tests four stocks' luck, not the engine. Three of the original seven were dropped before launch for errors the AI made (a dead merger, ignored distributions), which says something about the remaining four.

### 14.2 Too few decisions to learn from

The real-money bar asks for at least 30 closed positions and 50 scored value calls by 2029. With paid runs stopped and the strict rules unchanged, the fund may not make 30 decisions in three years. A test that cannot reach its own minimum sample cannot pass or fail; it can only run out of time.

### 14.3 Shadows that cannot be promoted in time

New ideas go first to shadow sleeves and can be promoted only at a quarterly review on their forward record, with no changes in the 12 months before a checkpoint. A sleeve started in January 2027 with 6- or 12-month holds will have one or two completed cohorts by the December 2027 freeze for the 2028 checkpoint. The fairness rules are sound, but together they make it nearly impossible for anything new to reach the fund before the first checkpoint.

### 14.4 What a better choice would have been

Either launch the fund only once a method had passed a free baseline test, or launch it explicitly as a forward test of the mechanical rules that held up (for example, the trap-score basket or the barely-changed-10-K rule), with enough positions a month to reach a meaningful sample in three years, and with SPY as the default holding.

## 15. What the engine never tried, and why

A reviewer should know what is missing, because absence of evidence here is not evidence of absence.

* **Concentrated, long-held compounders.** Buffett's actual method from the 1970s onward: a handful of great businesses held for decades. The engine always diversified (up to 8 generals, 15 or 30 names in tests) and always had a sell rule (base value, conservative value, two years, six or twelve months). A buy-and-hold test of the Phase 1 quality list with no valuation cap was never run.
* **Pre-2016 history.** Not bought (section 12.1).
* **Unlisted and OTC securities.** No price data; untestable here. This is where much of Buffett's partnership-era return came from.
* **Control and activism.** The engine cannot take control positions. A test of following 13D activists was queued but not run.
* **International markets.** Japan's governance reform is a live, documented catalyst; no data was available inside the environment's network allowlist.
* **Shorting.** Rejected: the AI-killed basket went up 27.5% a year.
* **Options, leverage and portable alpha.** Rejected as risk choices, not edges; never quantified.
* **Earnings-call transcripts and other alternative data.** No free source.
* **Post-cutoff walk-forward of the AI reader.** The only clean test of an AI reader is on filings published after its training data ends. Proposed in the backlog; not yet possible in useful size.

## 16. Six decisions examined

Abstract criticism is easy to agree with and hard to act on. These six concrete decisions show the patterns above in single cases.

### 16.1 Adobe as the only large-cap buy (16 December)

Of 484 S&P 500 companies screened, valued and read, exactly one qualified: Adobe, with a "narrow, eroding" moat, about 50% below the DCF value and right at its buy line. Read critically, the engine's single buy was a company it judged to be losing its moat, bought because the market had already marked it down. That is the value-trap pattern the backtest had found (GILD, BIIB, LYB, CPRI), arriving through the front door. The engine's rules made "eroding" cost an extra 10 points of margin of safety, and Adobe cleared it, so the rules worked as written. The rules were the problem.

### 16.2 IMXI on a dead takeover (17 December)

The first small-cap deep read valued International Money Express near a $16 takeover price. The deal had already been abandoned, but the AI read only the last 10-K, which predated the termination. The fix (feed the latest 10-Q and 8-Ks and say they override the 10-K) was right. The deeper lesson was missed: a reader that values a company from a static annual report will always be months behind the market, and adding documents only narrows the gap. That is the same reason announcement-day merger arbitrage failed (5.16).

### 16.3 AIV and STRS on values that ignored distributions (17-18 December)

The AI valued both companies on balance sheets that had since been paid out to shareholders as special distributions. Both were removed before launch. These were caught by a human-style check (did anything happen since the filing?), not by the AI's own quote check, because the quotes were accurate. Accurate quotes from stale documents produce confident, wrong values; quote checking measures honesty, not correctness.

### 16.4 Two passes in nine years (19 December)

In the blinded Partnership test the analyst passed SBBX in 2020 (+9.1% over 12 months) and VHC in 2022 (-9.8%). Every other read failed, including names that went on to double (Appendix D1). A design that produces two decisions in nine years cannot be evaluated and cannot run a fund. The strictness came from stacking independent vetoes (kill filter, conservative value, quote check, bear case); the chance of passing all of them was the product of four small numbers. No one decided the engine should make two decisions in nine years; it emerged from adding checks one at a time.

### 16.5 Killing Terns and Mirati (19 December)

The kill filter removed Terns Pharmaceuticals in 2025 (next 12 months +1,514%) and Mirati Therapeutics in 2017 (+1,337%) for cash burn. Both were drug developers trading near their cash, with trials pending. By Graham's numbers they were unattractive (burning cash, no earnings), and the filter followed its instructions. But these are exactly the names that made the killed basket return +27.5% a year, and the free biotech test (5.14) showed the pattern is systematic. A filter that throws away the best-performing category in its own universe because each member looks risky is optimising the wrong objective.

### 16.6 Launching the fund anyway (21 December)

By launch, the evidence said the deep-read process had no edge and the AI analyst had no skill on blinded filings. The fund launched with four deep-read picks and 60% in T-bills, and with paid runs stopped it has no regular source of new ideas. Claude recommended keeping it because it is free and honest. The critique is that a free experiment with no plausible way to pass its own bar is not informative; it is a placeholder. A better launch would have used the mechanical rules that survived testing, or been postponed.

## 17. Claims in this report a reviewer should challenge

* **"Nothing beat SPY."** True for what was tested, in one decade, with these costs. Momentum came close to an exception, and the biotech basket beat its index by a wide margin with a lottery profile.
* **"The AI has no stock-picking skill."** Shown for strict verdicts on blinded cheap-stock filings, and for one set of redline features. Not shown for other prompts, other models, other universes, or for the AI as a ranker on a large diversified basket. The tests were few and designed by the same system that wrote the prompts.
* **"The kill filter is a good risk filter."** One test, 559 reads, one decade. Its value depends on what the portfolio is for.
* **"The trap score is the most robust finding."** It was found on 2017-2025 and has not had a clean out-of-sample test.
* **"Merger arbitrage has no edge."** For a slow process using public filings with flat costs. Professional arbitrage earns its spread by pricing deal risk better and by size; neither was modelled.
* **"Buffett's edge came from corners a backtest cannot reach."** This is a convenient conclusion for a system whose tests failed. It may be true, but it is not evidence.


## Part III. What follows

## 18. Conclusions

1. **No testable edge over SPY on listed US stocks in 2016-2026.** Quality, value, deep value, AI reading, factor mixes, machine learning, tiny stocks, merger arbitrage at two entry points, spin-offs, buyback value, insider clusters and AI-extracted filing changes all matched or trailed SPY after costs.
2. **Most of that failure was designed in.** The DCF could not buy compounders (section 9). The AI was told to veto risk in a strategy that lives on its right tail (section 10). The fund defaults to cash while its bar says "beat SPY" (section 11). Each was a reasonable choice in isolation and a poor one in combination.
3. **What held up on sealed years is either below SPY or lottery-like.** Barely-changed 10-Ks beat small caps by 5-7 points a year and trailed SPY by 2-4. Biotechs below net cash beat XBI by a wide margin with a median loss. Momentum beat SPY over 2017-25 on the back of a few names. All three run as free shadows; none should get money on this evidence.
4. **The AI is a reliable reader and a poor forecaster.** It quotes accurately, catches real red flags and halves large losses, but its verdicts and extracted features carry no return information beyond cheap mechanical measures.
5. **The testing was honest in its rules and weaker in its reach.** One decade, small samples, many attempts, and one contaminated sealed window. The negative conclusion is robust for this decade; it says less about others.
6. **Advice to Jonathan, unchanged.** Real money belongs in a low-cost index fund. The engine is worth keeping only as a free, honest, live experiment.

## 19. Current state (20 December 2026)

* **Fund rules v1.2** from launch on 21 December 2026: no paid AI runs except ones Jonathan approves individually. Holdings at launch: SAFE, EGAN, FRPH, BL at 10% each; 60% T-bills.
* **Shadow sleeves:** lazy_10k, cash_biotech, cash_biotech_small, momentum_large (section 5.18). First cohorts fill at the 21 December close; new cohorts on the 1st of each month.
* **Weekly email** on Saturday mornings (Toronto) from 26 December, now with a "same fund with SPY instead of T-bills" line and a shadow section.
* **Nightly improvement task** at $0 AI cost; next items: takeover fingerprint (can a model trained on 2016-2020 targets predict 2021-2025 targets?), dividend cut to zero, new outside CEO buying stock, 13D activists, the event watcher and an OTC shadow. Sunday reports.
* **AI spend in December 2026** on the tracked runs: about $135, of which $4.62 this weekend (Stages 2 and 3, approved individually).
* **Pull request #2** holds all work since 18 December. It must be merged before 1 January (monthly shadow cohorts run from the main branch) and before 2 February 2027 (an old paid monthly run is still scheduled on main).

## 20. Constraints and questions for a reviewer

### 20.1 Constraints any suggestion must respect

* **Money:** no paid AI runs without Jonathan's approval for that run, after a cost estimate and a leak audit.
* **Data:** Sharadar 2016-2026 (no pre-2016, no OTC prices); SEC EDGAR full text and index since 1993 (free); Yahoo for live prices. No other paid data unless Jonathan agrees.
* **Fairness:** no edits to past picks or cohorts; rule changes only via shadow sleeves and quarterly reviews; no rule changes in the 12 months before a checkpoint; point-in-time data; sealed tests.
* **Liquidity:** the fund cannot buy below $250k a day or above 10% of daily volume (the shadow sleeves can test a lower floor).
* **Environment:** a cloud container with a host allowlist; paid jobs only through GitHub Actions.

### 20.2 Questions

1. **Is the framing salvageable?** Given section 7, is there any version of a "Buffett engine" that could reasonably be expected to beat SPY, or should the goal change (for example, to risk reduction within an index position, or to a watch-list generator for a human)?
2. **Should the DCF be dropped or rebuilt?** If rebuilt, how should growth and the margin of safety depend on reinvestment economics without simply rationalising high prices?
3. **How should the AI be used, if at all?** As a risk overlay on a diversified mechanical basket (trap-score top decile minus killed names, judged on drawdown, not return)? As a reader of only the filings a human would otherwise read? Is there an AI test design that avoids hindsight short of waiting for post-cutoff filings?
4. **Should the fund default to SPY?** And if it does, what should the real-money bar become?
5. **Is the single-decade problem worth $499?** Would a pre-2016 test change any decision, given that a positive result on 2000-2015 would not prove anything about today?
6. **How much should the three survivors be discounted** for the roughly 200 rules tried this week?
7. **Are the fairness rules too strict to learn anything by 2028?** Is there a way to keep the shadow-sleeve discipline but reach a usable sample in time?
8. **What is the cheapest decisive experiment?** If the reviewer could run one more test for free, which would most change what Jonathan should do?

## 21. Where things are in the repository

| Path | What |
|---|---|
| run_phase1.py, run_phase2.py, run_phase3.py, buffett/metrics.py, buffett/valuation.py, buffett/analyzer.py | Large-cap screen, DCF and moat analyst |
| run_backtest.py, run_smallcap.py | Survivorship-free large-cap test; XBRL small-cap screens |
| run_deepread.py, buffett/deepread.py, run_blind_backtest.py | Small-cap AI deep read and its blinded test |
| run_partnership.py, buffett/graham.py, buffett/events.py, buffett/partnership.py, run_blind_partnership.py | Partnership engine and its blinded test |
| run_sharadar_*.py, run_pattern_search.py, run_deals_backtest.py, run_deals_announce.py | Sharadar tests, pattern search, merger arbitrage and spin-offs |
| run_redline.py, run_redline_pilot.py, run_redline_stage3.py | Text-change and insider test; AI redline pilot and Stage 3 |
| run_cash_biotech.py, run_quality_momentum.py, run_shadows.py, paper/shadows/ | Biotech and momentum tests; shadow sleeves |
| run_fund.py, paper/fund/, run_scorecard.py | The paper fund, its rules, backlog, journal and scorecard |
| results/ | Every result file (Appendix A); results/llm_archive holds every AI answer |
| docs/ | This report and the earlier one |
