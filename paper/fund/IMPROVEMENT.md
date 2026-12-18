# Making the engine good enough for real money

## The bar for real money

Two checkpoints, matching the Ground Rules (judge over three years):

* **December 2028, after two years:** if every test below passes, a small real start (10-20% of the
  intended amount) is allowed. Otherwise the paper fund simply continues.
* **December 2029, after three years:** the full decision. The same tests, over three years.

The tests (tightened after the pre-launch Fable review, 18 Dec 2026):

1. **Same rules for the last 12 months.** No change to a buy, sell or sizing rule in the final year
   before a checkpoint. Bug fixes and reporting changes don't count.
2. **Beats a fair yardstick after costs.** The fund often holds a lot of T-bills, which flatters it in a
   falling market. So it is compared with a blend of SPY and T-bills that holds the same share of cash
   the fund held each day, and it must beat that blend over the whole period and in at least 6 of
   8 quarters (a coin flip manages 5 of 8 about a third of the time). It must also beat plain SPY over
   the whole period.
3. **Falls no further than the matched blend** at its worst point.
4. **Breadth, not one lucky stock.** At least 30 closed positions, with average return above the
   benchmark, and the edge must survive removing the single best position.
5. **The engine's values are right more often than not.** On the forecast scorecard, at least 50
   finished value calls, more than half reaching value by their deadline.
6. **Each sleeve earns its place.** A sleeve stays only if it beats its own benchmark (cash-matched)
   since inception. Sleeves that don't are cut or rebuilt, and the rebuilt version restarts its record.
7. **The number rules hold up on clean history.** The parts with no AI in them (screens, valuation,
   Graham numbers, sell rules) are backtested survivorship-free over at least 15 years on paid data
   that includes delisted companies, and show an edge. The AI reading can't be backtested honestly,
   because the models already know how those years turned out, so it is judged on the live record only.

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
| 14 | Quality sleeve is Claude's judgment, not the engine's mechanical buy list | Fable review: only ADBE is an engine BUY; 6 of 12 picks sit above engine value; moat reads were an in-session pass on excerpts. Sleeve relabelled; next: a mechanical shadow sleeve of engine BUYs only, and the full API moat read | Open (March review) |
| 15 | DCF fixes: subtract stock-based pay, mid-cycle base, cap growth for eroding moats, allow negative growth | Fable review: 10% growth = ~24x owner earnings, 0% = ~11x; ADBE's stock pay is 27% of net income | Open (test on Sharadar data) |
| 16 | Re-check small-cap values against distributions and events since the 10-K | AIV and STRS paid $1.30 and $5.00 liquidating distributions after the 10-K the read used; both fail the buy rule on current facts and were dropped before launch | Folded into item 1 |
| 17 | Give the Partnership reader the financial-statement notes, not mostly Business and MD&A; keep 8-K exhibits | Fable review: ~50k of 140k characters reach the notes, where hidden assets and debt terms sit | Open |
| 18 | Small-cap sell targets should drop by any distribution paid while held | A liquidating distribution lowers the remaining value per share | Open |
| 19 | Quote check should also test that a quote supports its claim, and require 100% found | Fable review | Open |
| 11 | Read the 10-Ks of the main competitors | A moat is relative; the company's own report always says its position is strong | Open |

## Version history

| Version | From | Change |
|---|---|---|
| 1.0 | 2026-12-21 | Launch: three equal sleeves, rules in `policy.md`. Pre-launch fixes from the Fable review: dividends and splits counted, Partnership files only add names, 2-year rule for generals coded, orders never dated before their git commit, missing prices retried |

## Weekly log

New observations are added here by each weekly review, newest first.
