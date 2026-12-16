# Out-of-sample backtest summary (survivorship-free)

Each test rebuilds the S&P 500 as it stood on the screen date (acquired, renamed and
bankrupt members included), uses only filings made by that date, and holds equal-weighted
to December 2026. Total returns include dividends. Run with `python run_backtest.py --as-of DATE`.

| Screen date | Top 25 by screener | Rest of index | Top 50 that were ≥25% below value | SPY |
|---|---|---|---|---|
| 2017-03 (9.8 yrs) | +13.1%/yr | +13.7%/yr | +14.1%/yr (GILD, AAPL, BIIB, QCOM, CPRI) | +13.5%/yr |
| 2019-03 (7.8 yrs) | +13.6%/yr | +13.9%/yr | +4.0%/yr (GILD, BIIB, LYB, SWKS, CPRI) | +14.0%/yr |
| 2021-03 (5.8 yrs) | +9.6%/yr | +9.9%/yr | +9.0%/yr (BIIB, REGN) | +11.7%/yr |
| 2023-03 (3.8 yrs) | +11.6%/yr | +13.2%/yr | +3.4%/yr (REGN, RHI, EXPD, NVR) | +16.6%/yr |

## What it says

* The quality screen on its own matched the market; it did not beat it. Its picks trailed the rest of the
  index by 0.3–1.6 points a year in every period.
* Adding the valuation filter did not fix that. The "cheap" quality names were mostly value traps:
  biotechs facing patent cliffs (Gilead, Biogen), cyclicals at peak earnings (LyondellBasell, Robert Half,
  homebuilders) and fading brands (Capri). Apple in 2017 was the one big winner.
* Those traps are what Phase 3's moat check is for: an eroding moat (patent expiry, cyclical peak)
  should block the buy. That part can't be backtested cheaply, because it needs the 10-Ks as of each date.
* The earlier Phase 2 result (buying below value beat the S&P by 12 points over the next year) used today's
  survivors and overstated the edge. Treat this table as the honest number.

## Caveats

* Only ~4 screen dates, and few "cheap" names per date: small samples.
* XBRL starts ~2009, so the 2017 screen saw 7 years of history, not 10.
* SPY is cap-weighted and rode mega-cap tech; the equal-weighted "rest of index" is the fairer comparison for the screener.
* 3 of ~500 old tickers couldn't be matched to SEC data; acquired names have no return (missing, not zero).

## Follow-up: can trap filters or mid-cycle valuation rescue the cheap picks?

Scoring old 10-Ks with an AI model isn't a clean test: any model trained after 2017 already knows how Gilead
or Capri turned out. So the trap check was done with signals computed only from filings available then:

* **shrinking**: revenue fell over the last 3 years
* **peak_margin**: last 2 years' operating margin above 1.3x the company's own decade median
* **fading_roic**: last 3 years' ROIC below 75% of its decade median

And a **mid-cycle value**: owner earnings = median owner-earnings margin × recent revenue (never above the 3-year average).

| Screen date | ≥25% below value | ...no trap flags | ≥25% below mid-cycle value | ...no trap flags | SPY |
|---|---|---|---|---|---|
| 2017-03 | +14.1%/yr (5) | +6.3% (2) | +16.0% (4) | +6.3% (2) | +13.5% |
| 2019-03 | +4.0% (5) | +0.9% (2) | +6.2% (3) | +3.2% (1) | +14.0% |
| 2021-03 | +9.0% (2) | +9.0% (2) | +1.3% (1) | +1.3% (1) | +11.7% |
| 2023-03 | +3.4% (4) | +2.3% (3) | +18.2% (1) | +18.2% (1) | +16.6% |

(count of names in brackets)

* **Trap flags hurt.** They threw out Apple (fading ROIC in 2017) and Qualcomm (shrinking revenue) — the two
  biggest winners — while keeping Capri. Mechanical signs of decline flag turnarounds as often as traps.
* **Mid-cycle valuation helped in 3 of 4 periods** (it dropped LyondellBasell, Robert Half and NVR at peak
  earnings), but with 1–4 names per period that is anecdote, not evidence.
* Bottom line: with free data since 2009, no version of the cheap-quality rule shows a reliable edge over the
  index. Mid-cycle valuation looks like the better default for cyclicals but is not yet switched on in Phase 2; trap flags are reported, not used.
