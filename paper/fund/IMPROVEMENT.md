# Making the engine good enough for real money

## The bar for real money

Two checkpoints, matching the Ground Rules (judge over three years):

* **December 2028, after two years:** if every test below passes, a small real start (10-20% of the
  intended amount) is allowed. Otherwise the paper fund simply continues. Two years can't produce the
  full sample, so the counts are lower here: at least 15 closed positions (test 4) and 25 finished
  value calls (test 6). Calls are scored at their 24-month deadline at the latest, so the December 2026
  calls are all finished by then.
* **December 2029, after three years:** the full decision. The same tests, over three years.

The tests (revised 18 Dec 2026 after the Fable review and an outside AI review; value investing is
lumpy, so the tests look at the whole period and at breadth, not at quarter-by-quarter wins):

1. **Same rules for the last 12 months.** No change to a buy, sell or sizing rule in the final year
   before a checkpoint. Bug fixes and reporting changes don't count.
2. **Beats its own style benchmark, fairly.** The fund is compared with its style benchmark (IWM;
   IWC for micro caps) mixed with T-bills in the same cash share it held each day, and must beat it
   over the whole period after costs. Each source of ideas must earn more on the money it used than
   IWM did over the same holding periods, or it is cut or rebuilt.
3. **Beats the real alternative.** The fund as a whole must beat plain SPY over the whole period.
   That is partly a bet on small-cap value versus mega-cap tech, but owning SPY is what this money
   would otherwise do, so the engine has to clear it.
4. **Breadth, not one lucky stock.** At least 30 closed positions, the edge survives removing the
   single best position, and the average winner's gain times the hit rate beats the average loser's
   loss times the miss rate by a clear margin (positive expected value per position).
5. **Few permanent losses.** Fewer than 20% of closed positions end in a loss of more than 30%. If
   more do, the test can still pass on slugging: the average winner must then gain at least three
   times what the average loser lost (cheap stocks can win big and lose often and still beat the market).
   Drawdowns are reported (worst drop, Sortino and Calmar ratios) but not used as a pass/fail test:
   a concentrated small-cap book will fall further than an index in a bad year.
6. **The engine's values hold up.** On the forecast scorecard: at least 50 finished value calls, a hit
   rate above 50%, and the engine's low or downside values holding (the price not ending below them)
   in at least 80% of calls.
7. **The AI passes its own exams.** The poison-pill test (traps planted in real filings, backlog 20)
   catches at least 95% of the traps, and the arithmetic audit (backlog 21) finds share counts and net
   debt right in at least 90% of reads.
8. **The number rules work as a funnel.** On survivorship-free paid data, the screens must keep most
   of the eventual winners (high recall) and the corrected DCF must not favour value traps. They don't
   need to beat the market on their own; the AI reading is the claimed edge and is judged on the live
   record, because models trained later know how past years turned out.

## How improvement works

* Every weekly review ends with at least one observation about the engine (below, in the log).
* At each quarterly review, the backlog is ranked. A proposed rule change first runs as a **shadow
  sleeve** (tracked on paper beside the fund, no money) and replaces the live rule only after its own
  out-of-sample record beats it, or when it fixes an outright bug. This keeps us from tuning the engine
  to fit the past.
* At each quarterly review, Fable (a different, larger Claude model) reviews the code, the rules, the
  scorecard and the journal cold, without the earlier reviews' reasoning, and lists what it would change.
  Its findings go into the backlog like any other idea; it advises, it does not decide.
* Every adopted change gets a version number and a date. Results are reported per version.
* The engine's value estimates are scored over time: when a name reaches or misses its value, we learn
  whether the engine's numbers can be trusted (the "forecast scorecard", backlog item 7).

## Backlog

| # | Idea | Why | Status |
|---|---|---|---|
| 1 | (Done 18 Dec: deep reads now get the latest 10-Q and 8-Ks and are told they override the 10-K) Small-cap deep read must read the latest 10-Q and 8-Ks, not only the 10-K | IMXI was picked on a $16 merger that Western Union had already walked away from (8-K, 12 Nov 2026). Caught before launch and sold out of the plan | Open: due before the April 2027 run |
| 2 | Partnership kill filter may be too strict | The December trial passed 0 of 5 reads; a sleeve that is always in T-bills teaches nothing | Watch the January run's pass rate |
| 3 | Looser small-cap buy rule | Blind backtest: the strict rule bought 3 times in 8 years; the ranked top 10 returned +22%/yr vs IWM +7% (with survivor and leakage caveats) | Needs a cleaner test |
| 4 | Mid-cycle (normalized) valuation for quality picks | Helped in 3 of 4 backtest periods, small samples | Test at the March review |
| 5 | A sell rule for quality names (for example above 1.2x owner-earnings value) | Today they are only sold when a new quarter drops them | Open |
| 6 | Size positions by conviction and margin of safety | All sleeves are equal-weight or fixed slots today | Open |
| 7 | Forecast scorecard: track every value estimate against what happened | The only direct test of whether the engine's valuations are right | Built: `run_scorecard.py`, updated every Friday in `results/scorecard.md` |
| 8 | (Done 18 Dec: Sharadar SF1+SEP 2016-2026 incl. delisted, release sharadar-2026-12-18) Longer, survivorship-free price and fundamentals history | Needed for bar item 8. First result (`run_sharadar_backtest.py`, results/sharadar_backtest.md): the Partnership candidate list beat the tradeable small-cap universe (median 12-month return +6.2% vs -1.7%, ahead 6 of 9 years); strict mechanical Graham buys alone made +1.2%/yr, mostly in T-bills, with half of closes losing >30% | Funnel passes; DCF test next |
| 9 | Read the proxy statement (DEF 14A) for each finalist | Shows how management is paid and how much stock they own: Buffett's test of whether they think like owners | Open |
| 10 | Read 3-5 years of letters and MD&A, not one 10-K | Checks candor: did management do what it said it would? One report can't show that | Open |
| 12 | Quote check: drop any pick whose quotes aren't in the filing | Catches the AI inventing evidence | Built: `buffett/quotecheck.py`, in the Partnership run from January (all 48 Phase 3 quotes checked out) |
| 13 | (Done 18 Dec: Partnership passes get an independent Opus bear-case read; dropped if a quote found in the filings breaks the downside, or if the read is missing) A skeptic read: a separate pass that argues only the bear case; buy only if the bull case survives it | One read tends to talk itself into a stock | Done; extend to the small-cap read before April |
| 14 | (Done: removed from the fund before launch, kept as an unfunded shadow) Quality sleeve is Claude's judgment, not the engine's mechanical buy list | Fable review: only ADBE is an engine BUY; 6 of 12 picks sit above engine value; moat reads were an in-session pass on excerpts. Sleeve relabelled; next: a mechanical shadow sleeve of engine BUYs only, and the full API moat read | Open (March review) |
| 15 | DCF fixes: subtract stock-based pay, mid-cycle base, cap growth for eroding moats, allow negative growth | Fable review: 10% growth = ~24x owner earnings, 0% = ~11x; ADBE's stock pay is 27% of net income | Tested 19 Dec (results/sharadar_dcf.md, 31k company-months 2022-25): no variant gives the large-cap DCF an edge (cheapest fifth ahead 2 of 4 years for all). All fixes together are most conservative and did slightly better in the buy zone (+10.3% vs +8.7% median). Propose for the unfunded S&P shadow at the March 2027 review |
| 16 | Re-check small-cap values against distributions and events since the 10-K | AIV and STRS paid $1.30 and $5.00 liquidating distributions after the 10-K the read used; both fail the buy rule on current facts and were dropped before launch | Folded into item 1 |
| 17 | (Done 18 Dec: Business 15k, MD&A 30k, key notes found by heading and guaranteed a place) Give the Partnership reader the financial-statement notes, not mostly Business and MD&A; keep 8-K exhibits | Fable review: ~50k of 140k characters reach the notes, where hidden assets and debt terms sit | Open |
| 18 | Small-cap sell targets should drop by any distribution paid while held | A liquidating distribution lowers the remaining value per share | Done 19 Dec (v1.1, bug fix): `Book.target` scales every sell price by the dividend part of Yahoo's adjustment since the pick (a $5 payout on a $20 stock takes a $30 target to $22.50); applies to Partnership generals too. Unit-tested (payout, split, 1% dividend). The Sharadar backtests already compared targets on this basis |
| 19 | Quote check should also test that a quote supports its claim, and require 100% found | Fable review | Open |
| 20 | Poison-pill test: plant realistic traps (related-party lease, warrant overhang, covenant breach, going concern, customer concentration) in 20 real filings and check the kill filter and analyst catch them | Outside review: the only fast test of whether the reader catches traps | Open (January, ~$5) |
| 21 | Arithmetic audit: check the AI's diluted share count, net debt and preferred stock on 30 random reads | Outside review: a good essay on a wrong share count is worthless | Open |
| 22 | Track the rejects: every 6 months, see how a sample of kill-filter and triage rejects performed | Outside review: catches a funnel that is too paranoid. Possible now that every answer is archived | Open (June 2027) |
| 23 | Freshness check before every decision: read every filing between the last 10-K and the trade date | Outside review and IMXI/AIV/STRS; EGAN, 23 Dec | Done 24 Dec (v1.4). The 19 Dec note here was wrong: the 17 Dec picks predate it, and the readers' 8-K text kept only the cover document, dropping the press release with results and guidance. Now `buffett/freshness.py` feeds the newest 10-Q, earnings release with exhibits and later 8-Ks, picks record `read_through`, and the fund won't buy, or sell on value, until the newest 10-K/10-Q/earnings release has been read (`value_checks.csv` for holdings) | Done |
| 24 | Normalised maintenance capex instead of min(capex, D&A) | Outside review: understates upkeep in capital-heavy or inflationary businesses | Tested with item 15 (Greenwald method: capex minus PP&E/sales x sales growth). Same conclusion |
| 25 | Walk-forward test on filings published after the models' training cutoff | The only clean history for the AI reader | Open |
| 26 | Rank ideas across sources when the pool is full (expected value per unit of downside, against T-bills) | Outside review: one pool where every general and workout competes. Today the first to arrive gets the room | Part done (19 Dec, v1.1): the Partnership analyst now reads the least trap-like candidates first (size, no dilution, buybacks, no code flag; `trap_score`), which split Sharadar candidates 8 of 9 years (results/sharadar_features.md). Cross-source ranking still open |
| 27 | Workout model: filing-sourced break price (pre-announcement price, adjusted for the market), close-probability range, and risk/reward, not just the spread | Outside review. The analyst already gives a downside value and probability; make the break price explicit and checked | Open |
| 28 | Deal-milestone watch: re-read 8-Ks, proxies, antitrust and financing news on every workout weekly and re-price | Outside review; the weekly review does this by hand today | Open |
| 29 | Activist signal: SC 13D filings, insider cluster buying and "strategic alternatives" announcements as catalysts for generals (the Partnership's "controls", borrowed) | Outside review: a cheap net-net with an activist is a different bet from one without | Open |
| 30 | Melting ice cube: recompute liquidation value per share each quarter from the 10-Q; sell early if it is shrinking (burn, dilution, pay) | Outside review | Tested 19 Dec (results/sharadar_cushion.md): a hard sell-on-shrink rule is not supported (shrinking cushions did not predict worse years across 3,728 stock-months). Re-targeting the sell price to the latest value each quarter did best in the mechanical fund (+4.9%/yr vs +1.2%, drawdown -25% vs -45%, 37 trades). Shadow sleeve from Q1 2027 with item 35; decide at a quarterly review |
| 31 | Odd-lot tenders and spin-off Form 10s as extra workout sources | Outside review; spin-offs are already searched (10-12B/G) | Open |
| 32 | Footnote hunt for hidden assets: land at old cost, unconsolidated stakes, securities, NOLs, overfunded pensions | Outside review; overlaps item 17 | Open |
| 33 | (Done 19 Dec, v1.1: `graham.ttm_ocf` = last fiscal year + latest year-to-date 10-Q - same period a year before; matched Sharadar's trailing figures for 10 of 10 test companies; used for every possible Partnership candidate) Trailing-twelve-month cash burn from 10-Q year-to-date figures | Outside code review: annual OCF can be 15 months stale | Done |
| 34 | (Done 19 Dec, v1.1: `events.find_dissolutions` reads each universe company's latest proxy from the last 120 days and adds those proposing a plan of liquidation or dissolution to the workouts) Find dissolution and liquidation plans in ordinary proxies | Outside code review | Done; ~1 s per proxy |
| 35 | Let winners run: when a general comes within ~10% of its sell price, re-read the latest 10-K/10-Q; raise the target if value has grown, sell only if the gap has closed | Outside review: frozen targets clip multi-baggers at 1.5-2x and pay a round trip to rotate. Partnership names re-picked monthly already get fresh values; small caps only each April. Run as a shadow first (sell vs re-read) since an AI re-read can rationalise holding | Open, shadow from Q1 2027 |
| 36 | Event-driven workouts: a daily EDGAR index watcher (no AI cost) for SC TO-T/TO-I, DEFM14A, SC 13D, 8-K items 1.01/1.02/2.01/5.02, calling the AI only on a new qualifying filing | Outside review: deal spreads close within days, the monthly run sees them late | Open, top priority after the poison-pill test (Feb 2027) |
| 37 | Less picked-over ponds: OTC and "dark" SEC-reporting companies with no coverage, as an unfunded shadow source | Outside review: the listed small-cap screens found no edge 2011-2025. Liquidity floor still applies to any real buy | Open (shadow) |
| 38 | Odd-lot priority in issuer tenders (SC TO-I): <100-share holders are taken in full | Outside review; tiny in dollars (a few $k), so a side pocket at most | Folded into 31 |
| 39 | (Tested 20 Dec, no change) Announcement-day merger arbitrage: buy cash-deal targets at the close after their own 8-K item 1.01, hold to payout | Nightly queue item (a). results/deals_announcement.md: 2,067 deals; the next close after the 8-K already prices most of the deal (median spread +0.9%). Chosen rule (cash, spread 0-25%) sealed 2021-25: -0.4% mean per deal, -1.6% vs T-bills, 3% lost >20%. No edge after costs; not shadowed | Closed |
| 40 | (Tested 21 Dec, no change) Forced selling: dividend cut to zero, fall below $5, Russell-style deletion | Nightly queue item (a), from Jonathan's "modern Security Analysis" message. results/forced_selling.md: all trail IWM on the sealed 2021-25 years | Closed |
| 41 | (Tested 23 Dec, no change) Takeover fingerprint: rank stocks by how much they look like past takeover targets, buy the top 30 monthly | Nightly queue item (b). results/takeover_fingerprint.md: a simple model trained on 2017-19 does find targets (sealed 2021-24 top-30 hit rate 8.5% vs 4.6% base, 1.8x), but the names it likes are cheap, falling, unprofitable tech and energy small caps that lose: sealed 2021-25 top 30 -3.9%/yr vs IWM +7.0%, 2 of 5 years ahead. Training years lost too. Not shadowed | Closed |
| 11 | Read the 10-Ks of the main competitors | A moat is relative; the company's own report always says its position is strong | Open |

## Version history

| Version | From | Change |
|---|---|---|
| 1.2 | 2026-12-21 | Jonathan's choice, 19 Dec, before launch: no paid AI runs. Blinded AI, pattern-search, tiny-stock and deals backtests found no edge over the market (results/blind_partnership.md, pattern_search*.md, deals_backtest.md), so the monthly Partnership run and the April small-cap read are stopped. The fund launches with SAFE, EGAN, FRPH, BL and T-bills. Nightly work tests the untested corners on paper at no AI cost (announcement-day deals, unlisted SEC filers); any new source joins only as a shadow first |
| 1.3.1 | 2026-12-21 | Jonathan asked 21 Dec whether moving idle money in and out of SPY pays trading costs: it didn't. Every move into or out of the parking fund (the opening $100k purchase and the money each trade takes out or puts back) now pays 0.05% per side (config cash_proxy_cost; spread plus a commission allowance), also in the T-bill comparison line. Before the first trade, so no past result changes |
| 1.4 | 2026-12-24 | Check first (Jonathan's standing rule, 24 Dec): buys need a pick whose `read_through` covers the newest 10-K, 10-Q and earnings release up to the fill day; value-based sales wait until a holding's value is re-checked against its newest report (`value_checks.csv`, add-only; the latest check replaces the pick's values from its date). The AI readers now get earnings-release exhibits. Applies from 24 Dec, so the 21 Dec buys replay unchanged. First checks (23 Dec, from each company's newest 10-Q and release): SAFE $9.80/$16.40 (was $10/$19), EGAN $4.10/$6.40 (was $5.15/$8.80; fails the buy rule; thesis broken), FRPH $18.60/$29.20 (was $18.90/$30.10), BL $24/$40 (was $25.50/$42.50; low below the price paid) |
| 1.3 | 2026-12-21 | Jonathan's choice, 20 Dec, before launch, after the critical post-mortem: money not in a pick is held in SPY instead of T-bills, because the bar is "beat SPY" and a fund 60% in T-bills cannot meet it. The weekly report keeps a line for the same fund with idle money in T-bills, and the SPY/IWM + T-bills yardsticks |
| 1.1 | 2026-12-21 | Better inputs, no rule change (built 19 Dec, in force from launch): trailing-twelve-month cash flow for Partnership candidates (item 33); liquidation plans found in ordinary proxies (item 34); bear-case read on Partnership passes (item 13); analyst reads the least trap-like candidates first, not the cheapest (item 26, Sharadar feature study); sell targets drop by distributions paid while held (item 18); workout costs by liquidity tier; workouts may use up to 60% while fewer than 4 generals are held (set before launch) |
| 1.0 | 2026-12-21 | Launch, rules in `policy.md`. One pool of money (generals up to 8 and 70%, workouts up to 4 and 30%, rest T-bills) fed by the small-cap deep read and the Partnership run; the S&P 500 quality picks are an unfunded shadow. Liquidity-based trading costs. Pre-launch fixes from the Fable review and two outside code reviews: split-proof sell targets, one-year bar on names sold for a broken thesis, workouts net of round-trip costs with a 3% minimum net spread, notes-first 10-K packing for the Partnership reader, 10-Q and 8-Ks in small-cap deep reads, no paid reads of stocks trading under $250k a day, minority interest and restricted cash out of NCAV, S-4 deals searched; dividends and splits counted, Partnership files only add names, 2-year rule for generals coded, orders never dated before their git commit, missing prices retried |

## Weekly log

New observations are added here by each weekly review, newest first.

- 24 Dec: re-checked the four holdings against their newest filings after Jonathan asked (an outside analysis had flagged EGAN). Three of the four picks rested on annual reports 7-10 months old, and none had read the latest 10-Q or earnings release. EGAN's guidance (3 Sep, before the pick) already showed a loss for the year; its re-checked low value is below the price paid. BL's low value is also slightly below the price paid, though the business is intact. SAFE and FRPH still pass at lower values. Built v1.4 (check first) and recorded the checks in value_checks.csv.
- 23 Dec (nightly, $0): takeover fingerprint (item 41). A logistic model on 15 point-in-time numbers plus sector, trained on 2017-19 month-ends (302k stock-months, 5.1% became targets within a year), flags targets at 1.8x the base rate in the sealed 2021-24 years (AUC 0.57), yet the top 30 each month returned -3.9% vs IWM +7.0% and the universe +3.5%: the takeover premium on the hits does not pay for the many weak, falling small caps the model favours. Closed, no shadow.
- 22 Dec (nightly, $0): three dormant panic shadow sleeves added to run_shadows.py (panic_buyer, panic_buyer_jm without tech or airlines, panic_value from the value-watchlist rules on EDGAR data). They form a cohort only in a month when SPY is down 10%+ over 3 months, 12-month hold vs SPY. Dry run on 9 Apr 2025 (SPY -16% over 3 months): panic_buyer picked 13 names (TER, ON, ZBRA, WST, ANET, LULU, FSLR, NVDA, ALGN, NOW, HUBS, BX, WSM), panic_buyer_jm 5 (WST, LULU, ALGN, BX, WSM). The large-cap list no longer needs a year of prices (the momentum sleeves still drop names without a momentum figure). panic_value picked 25 (cheapest: GM, M, ORLY, COKE, CMCSA); ORLY and COKE look cheap only because the dry run uses today's split-adjusted Yahoo prices with share counts from before their 2025 splits, which cannot happen in live use (no future splits). SPY on 22 Dec: -5.1% over 3 months, so all three stay dormant.

- 21 Dec (nightly, $0): forced/mechanical selling (results/forced_selling.md, run_forced_selling.py). Dividend cut to zero, first fall below $5, and Russell-style rank moves (out of the top 3000; top 1000 down to 1001-3000), bought 1 or 3 months later and held 12 months. Training years looked strong only because of the 2020 rebound; on the sealed 2021-25 years every event trailed IWM (-3 to -20 points; sub-$5 buys lost >30% half the time). The better half by trap score roughly matched IWM for the 1000-to-2000 movers, nothing more. No edge; not shadowed.

- 20 Dec ($0, Jonathan asked to test "buy steady businesses at the low end of a value range"): results/value_watchlist.md (run_value_watchlist.py). ~440 steady non-tech, non-financial businesses a month; value = median owner earnings at 10%/8% + net cash. 155 buys 2020-26: +14.4 points vs SPY overall, but all from the 2020 crash (+58.6); 2021-26 buys trailed SPY by 12.8 points (52% beat it, 19% lost >30%). Value watchlist alone is not an edge; it works as part of the panic rule. Not shadowed separately (the panic shadows cover it).

- 20 Dec ($0, Jonathan asked how the engine can learn patience): panic-buyer tests (results/panic_buyer.md, run_panic.py). Waiting in T-bills and buying SPY only after a 15-30% fall grew +3.8% to +7.1%/yr since 1993 vs +10.6% for always holding SPY: waiting costs more than the crashes it dodges. Single names: quality large caps down 30%+ in 3 months while SPY also fell 10%+ beat SPY by +14.3 points over the next 12 months in the sealed 2021-25 years (20 names, 55% beat SPY; train +29.5) but only three episodes in 9 years (Jan 2019, Apr 2020, Jul 2022). The same fall without a market fall (company-specific) lost to SPY by 11.4 points sealed. Candidate rule for a dormant shadow that fires only in market panics; tiny sample.

- 20 Dec ($0, after the outside "SPY-core barbell" review): results/barbell.md (run_barbell.py). Barbell of 70% cap-weighted large-cap momentum (bottom fifth by quality dropped), 20% biotechs below cash, 10% SPY, 12 monthly slots held 12 months, mid-2018 to Nov 2026: +19.6%/yr vs SPY +14.4%, but 25.9% volatility and a -39% worst drawdown vs -22%. In-sample: both sleeves were picked from this week's winners. Biotech did not cushion momentum in 2022 (barbell -21.7% vs SPY -9.7%); the sleeves move together (+0.45). Phase 1 quality top 25 without the DCF, cap-weighted, beat SPY in 3 of 4 screens (2017-23), mostly through Apple as the biggest weight; equal-weighted it trailed. Barbell added as the spy_barbell shadow from the January cohort (rule fixed today); no money moves on this backtest.

- 20 Dec (Jonathan approved ~$5): Redline Stage 3 (results/redline_stage3.md). Haiku read all 6,691 blinded 10-K diffs (2017-20, 2022-25) for $4.48. The AI features add nothing: on the sealed years the free least-changed-10-K rule made +12.6%/yr, its AI-filtered versions +12.5% and +11.4%, and AI-only rules trailed the base in training. Spot-check 12 of 20 right. AI reading of redlines stops here; the free lazy_10k shadow continues.

- 20 Dec (Jonathan approved the ~$1 pilot): Redline Stage 2 pilot (results/redline_pilot.md, redline_pilot_spotcheck.md, redline_pilot_audit.md). Haiku read 200 blinded 10-K diffs from 2017-2020 for $0.14: 99% of quotes verbatim, 15 of 20 hand-checked answers right; existential-risk count over-counted, pricing sometimes confused with mix. Definitions to tighten before Stage 3. Stage 3 (all 6,780 train+test 10-K pairs) would cost about $5; it waits for Jonathan's OK.

- 20 Dec (nightly): announcement-day merger arbitrage (results/deals_announcement.md). Entering at the close after the target's 8-K item 1.01 gains 42 days over the old entry but no spread: the market has priced the deal by then (median spread +0.9% vs +0.6% later). Best train rule, cash deals with a 0-25% spread, lost 1.6 points to T-bills per deal in the sealed 2021-25 test. Wider spreads mean more breaks. Not shadowed. Merger arb on filings is closed as an edge for this engine.

- 20 Dec (Jonathan's evening with outside-AI ideas): free tests. Stage 1 "Redline" (results/redline_stage1.md): 10-Ks that barely changed from last year's beat the top-half trap-score universe in the sealed 2022-25 test (+10.5%/yr vs +3.8%, IWM +6.2%, SPY +14.2%; 4 of 4 years); insider cluster buying lost in every variant. Biotechs below net cash with 2+ years of runway (results/cash_biotech.md): sealed 2021-25 +28.4% average vs XBI +5.9%, a lottery (median -10.6%). Large-cap 12-1 momentum (results/quality_momentum.md): +19.7% vs SPY +15.5% over 2017-25 but carried by a handful of names. All four rules now run as unfunded shadow sleeves (run_shadows.py, paper/shadows/), first cohorts formed 20 Dec, filled at the 21 Dec close; promotion only on their forward record at a quarterly review.
- 19 Dec (daily improvement): item 18 done (sell targets net of distributions). Blinded Partnership backtest: first full run ($28.77) invalid, its workout list saw takeover filings made after each test date (fixed in `events.recent_index`; results kept as results/blind_partnership_v1_INVALID.md); corrected re-run ($20.02, reusing valid answers) done the same day: no edge. 2 analyst passes in 9 Junes, engine +2.3%/yr vs IWM +9.9%; kill filter halves >30% losses but also removes the multi-baggers (results/blind_partnership.md). Experiments this month: $0.85 trial + $28.77 (paid from the $50 Jonathan added for this test, not the $15 experiment budget).
