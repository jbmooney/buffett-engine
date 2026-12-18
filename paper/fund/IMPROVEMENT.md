# Making the engine good enough for real money

## The bar for real money

Money goes in only when all of these hold. They are deliberately hard to meet, because one good year
proves very little (a coin flip beats the market about half the time).

1. **Two full years live** (to December 2028), with no change to the core rules in the last 12 months.
2. **Beats SPY after costs** over the whole live record, and in at least 5 of the last 8 quarters.
3. **Falls no further than SPY** at its worst point over the same period.
4. **Each sleeve that stays earns its place** against its own benchmark. Sleeves that don't are cut or rebuilt.
5. **The backtest agrees.** The same rules, run blind and survivorship-free over at least 10 years,
   show an edge of the same size. This needs paid data that includes delisted companies (for example
   Sharadar, about $50 a month); free SEC data only reaches back to 2009.
6. **Start small.** Year three starts with 10-20% of the intended amount and grows only if it tracks the paper record.

## How improvement works

* Every weekly review ends with at least one observation about the engine (below, in the log).
* At each quarterly review, the backlog is ranked and at most one or two changes are adopted.
  A change is adopted only with evidence: a backtest, or a failure the live record has shown at least twice.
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
| 11 | Read the 10-Ks of the main competitors | A moat is relative; the company's own report always says its position is strong | Open |

## Version history

| Version | From | Change |
|---|---|---|
| 1.0 | 2026-12-21 | Launch: three equal sleeves, rules in `policy.md` |

## Weekly log

New observations are added here by each weekly review, newest first.
