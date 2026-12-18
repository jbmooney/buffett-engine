# Making the engine good enough for real money

## The bar for real money

Two checkpoints, matching the Ground Rules (judge over three years):

* **December 2028, after two years:** if every test below passes, a small real start (10-20% of the
  intended amount) is allowed. Otherwise the paper fund simply continues.
* **December 2029, after three years:** the full decision. The same tests, over three years.

The tests (revised 18 Dec 2026 after the Fable review and an outside AI review; value investing is
lumpy, so the tests look at the whole period and at breadth, not at quarter-by-quarter wins):

1. **Same rules for the last 12 months.** No change to a buy, sell or sizing rule in the final year
   before a checkpoint. Bug fixes and reporting changes don't count.
2. **Beats its own style benchmark, fairly.** Each sleeve is compared with its style benchmark (IWM;
   IWC for micro caps) mixed with T-bills in the same cash share the sleeve held each day, and must
   beat it over the whole period after costs.
3. **Beats the real alternative.** The fund as a whole must beat plain SPY over the whole period.
   That is partly a bet on small-cap value versus mega-cap tech, but owning SPY is what this money
   would otherwise do, so the engine has to clear it.
4. **Breadth, not one lucky stock.** At least 30 closed positions, the edge survives removing the
   single best position, and the average winner's gain times the hit rate beats the average loser's
   loss times the miss rate by a clear margin (positive expected value per position).
5. **Few permanent losses.** Fewer than 20% of closed positions end in a loss of more than 30%.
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
| 1 | Small-cap deep read must read the latest 10-Q and 8-Ks, not only the 10-K | IMXI was picked on a $16 merger that Western Union had already walked away from (8-K, 12 Nov 2026). Caught before launch and sold out of the plan | Open: due before the April 2027 run |
| 2 | Partnership kill filter may be too strict | The December trial passed 0 of 5 reads; a sleeve that is always in T-bills teaches nothing | Watch the January run's pass rate |
| 3 | Looser small-cap buy rule | Blind backtest: the strict rule bought 3 times in 8 years; the ranked top 10 returned +22%/yr vs IWM +7% (with survivor and leakage caveats) | Needs a cleaner test |
| 4 | Mid-cycle (normalized) valuation for quality picks | Helped in 3 of 4 backtest periods, small samples | Test at the March review |
| 5 | A sell rule for quality names (for example above 1.2x owner-earnings value) | Today they are only sold when a new quarter drops them | Open |
| 6 | Size positions by conviction and margin of safety | All sleeves are equal-weight or fixed slots today | Open |
| 7 | Forecast scorecard: track every value estimate against what happened | The only direct test of whether the engine's valuations are right | Built: `run_scorecard.py`, updated every Friday in `results/scorecard.md` |
| 8 | Longer, survivorship-free price and fundamentals history | Needed for bar item 5 | Decide on a data provider |
| 9 | Read the proxy statement (DEF 14A) for each finalist | Shows how management is paid and how much stock they own: Buffett's test of whether they think like owners | Open |
| 10 | Read 3-5 years of letters and MD&A, not one 10-K | Checks candor: did management do what it said it would? One report can't show that | Open |
| 12 | Quote check: drop any pick whose quotes aren't in the filing | Catches the AI inventing evidence | Built: `buffett/quotecheck.py`, in the Partnership run from January (all 48 Phase 3 quotes checked out) |
| 13 | A skeptic read: a separate pass that argues only the bear case; buy only if the bull case survives it | One read tends to talk itself into a stock | Open |
| 14 | (Done: removed from the fund before launch, kept as an unfunded shadow) Quality sleeve is Claude's judgment, not the engine's mechanical buy list | Fable review: only ADBE is an engine BUY; 6 of 12 picks sit above engine value; moat reads were an in-session pass on excerpts. Sleeve relabelled; next: a mechanical shadow sleeve of engine BUYs only, and the full API moat read | Open (March review) |
| 15 | DCF fixes: subtract stock-based pay, mid-cycle base, cap growth for eroding moats, allow negative growth | Fable review: 10% growth = ~24x owner earnings, 0% = ~11x; ADBE's stock pay is 27% of net income | Open (test on Sharadar data) |
| 16 | Re-check small-cap values against distributions and events since the 10-K | AIV and STRS paid $1.30 and $5.00 liquidating distributions after the 10-K the read used; both fail the buy rule on current facts and were dropped before launch | Folded into item 1 |
| 17 | Give the Partnership reader the financial-statement notes, not mostly Business and MD&A; keep 8-K exhibits | Fable review: ~50k of 140k characters reach the notes, where hidden assets and debt terms sit | Open |
| 18 | Small-cap sell targets should drop by any distribution paid while held | A liquidating distribution lowers the remaining value per share | Open |
| 19 | Quote check should also test that a quote supports its claim, and require 100% found | Fable review | Open |
| 20 | Poison-pill test: plant realistic traps (related-party lease, warrant overhang, covenant breach, going concern, customer concentration) in 20 real filings and check the kill filter and analyst catch them | Outside review: the only fast test of whether the reader catches traps | Open (January, ~$5) |
| 21 | Arithmetic audit: check the AI's diluted share count, net debt and preferred stock on 30 random reads | Outside review: a good essay on a wrong share count is worthless | Open |
| 22 | Track the rejects: every 6 months, see how a sample of kill-filter and triage rejects performed | Outside review: catches a funnel that is too paranoid. Possible now that every answer is archived | Open (June 2027) |
| 23 | Freshness check before every buy: read every filing between the last 10-K and the trade date | Outside review and IMXI/AIV/STRS; extends item 1 to the Partnership and to fills | Open, top priority |
| 24 | Normalised maintenance capex instead of min(capex, D&A) | Outside review: understates upkeep in capital-heavy or inflationary businesses | With item 15 |
| 25 | Walk-forward test on filings published after the models' training cutoff | The only clean history for the AI reader | Open |
| 11 | Read the 10-Ks of the main competitors | A moat is relative; the company's own report always says its position is strong | Open |

## Version history

| Version | From | Change |
|---|---|---|
| 1.0 | 2026-12-21 | Launch: three equal sleeves, rules in `policy.md`. Two sleeves (small-cap deep read, Partnership), 50/50; the S&P 500 quality picks are an unfunded shadow. Liquidity-based trading costs. Pre-launch fixes from the Fable review: dividends and splits counted, Partnership files only add names, 2-year rule for generals coded, orders never dated before their git commit, missing prices retried |

## Weekly log

New observations are added here by each weekly review, newest first.
