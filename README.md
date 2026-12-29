# Buffett Engine

Three pipelines over the S&P 500, using free SEC EDGAR data and Yahoo monthly prices:

1. **Screener** (`run_phase1.py`): seven Buffett accounting tests over 10 years.
2. **Valuation** (`run_phase2.py`): Owner Earnings DCF for the shortlist and a backtest of past buying windows.
3. **10-K reader** (`run_phase3.py`): Claude scores moat, management and red flags for the top 25, then combines everything into a buy list.

Run them in order. Phase 3 needs Anthropic API credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`);
`--packs-only` fetches filings without calling the API.

```
pip install -r requirements.txt
export SEC_USER_AGENT="YourName your@email"   # SEC asks for a contact in the User-Agent
python run_phase1.py            # downloads ~500 filings (~4 min first time), then ranks
python run_phase1.py --no-fetch # re-rank from the local cache (~2 min)
python run_phase2.py            # valuation + backtest (~1 min)
python run_phase3.py            # 10-K reader on the top 25 (25 API calls) + buy list
```

Raw downloads are cached in `~/.cache/buffett-engine` (override with `BUFFETT_DATA_DIR`).

## The $100k paper fund

`run_fund.py` runs $100,000 of paper money by the engine's own picks from
21 December 2026 to 20 December 2029, as one Partnership-style pool fed by the small-cap deep read and the Partnership run (the S&P 500 quality picks are an unfunded shadow), with
next-close fills, trading costs, T-bill cash and the engine's sell rules. GitHub Actions marks it to
market every Friday (`.github/workflows/fund.yml`) and a weekly review emails a summary. Rules are in
`paper/fund/policy.md`; the improvement backlog and the bar for real money are in `paper/fund/IMPROVEMENT.md`.

## Circle of competence

`knowledge/` is what the engine has learned about businesses and industries: a plain-English file and a scenario
valuation per company, a lesson per industry, and dated predictions that are scored when they come due.
[knowledge/CIRCLE.md](knowledge/CIRCLE.md) is the map, [knowledge/METHOD.md](knowledge/METHOD.md) the method.
Run `python run_knowledge.py` to see what is studied next. No paid AI; files inform the fund but do not trade.

## Layout

| File | What it does |
|---|---|
| `buffett/fetch.py` | S&P 500 list, SEC companyfacts (8 req/s throttle), Yahoo monthly prices + splits |
| `buffett/normalize.py` | Maps XBRL tags to one annual schema, with ordered fallback tags per line item |
| `buffett/metrics.py` | Per-year ratios, the 10-year median + 8-of-10 consistency rule, the $1 retained-earnings test, red-flag fields |
| `run_phase1.py` | Splits main vs financials, scores, ranks, writes `results/` |
| `buffett/valuation.py` | Owner earnings, conservative DCF, split-adjusted market caps, point-in-time backtest |
| `run_phase2.py` | Values every company scoring ≥6 in Phase 1; writes `phase2_*` |
| `buffett/filings.py` | Finds the latest two 10-Ks and cuts out Items 1, 1A and 7 |
| `buffett/analyzer.py` | Structured-output prompt (Pydantic schema) for moat, candor, capital allocation, red flags |
| `run_phase3.py` | Runs the reader on the top 25, scores buyback timing, writes the buy list |

## Results files

* `results/phase1_report.md`: top 25, the sanity-check names, top 10 financials
* `results/ranked_main.csv`, `results/ranked_financials.csv`: every company, every metric's median, years passed, pass/fail and flags
* `results/yearly_metrics.csv`: the per-year ratios behind every median
* `results/data_coverage.csv`: which XBRL tags were used for each company, and who was dropped

## Rules

A test passes when the 10-year median meets the threshold **and** at least 80% of the
years with data meet it (8 of 10).

| Test | Pass rule | Notes |
|---|---|---|
| ROIC | > 15% | NOPAT / avg(equity + debt − cash). Tax rate = actual, clipped 0–35%. Negative invested capital with positive NOPAT is capped at 100% and flagged |
| ROE | > 15% | NI / avg equity. Negative-equity years are left out and flagged |
| Debt/earnings | long-term debt < 3× NI | Loss years fail |
| Gross margin | > 40%, stable | Also fails if the latest 3-year average is >5 pts below the first 3 |
| SG&A / gross profit | < 30% | |
| CapEx / NI | < 50% pass, < 25% ideal (`capex_to_net_income_ideal` column) | Coordinator's fix to the spec's reversed threshold |
| $1 retained-earnings test | Δ market cap ≥ Σ retained earnings | Retained = NI − dividends − buybacks + stock issued. If nothing was retained, passes when market cap didn't fall |

**Ranking.** Score = tests passed + 0.5 for each test that couldn't be computed
(custom XBRL tag, or no cost-of-sales line). Ties go to the company with more
computable tests, then to a quality score (average percentile of the medians).
Companies need 5 of 7 computable tests to be ranked.

**Financials** (banks, insurers, asset managers, brokers, consumer finance,
Berkshire) are ranked separately on ROE, debt/earnings and the $1 test only.
Payment networks (Visa, Mastercard) and ratings/data firms (Moody's, S&P Global) stay
in the main group.

## Known limitations

* **Survivorship bias.** The universe is *today's* S&P 500, so companies that failed
  or were dropped over the decade are missing. Backtested results look better than
  a screen run in 2016 would have.
* **Custom XBRL tags.** SEC companyfacts only includes standard us-gaap tags. Many companies
  (utilities, REITs, airlines, rails, plus some like Cadence, Snap-on,
  Expeditors) report cost of sales under their own tags, so gross margin (≈110 companies) and SG&A/GP (≈140)
  show "n/a". Fallbacks: CapEx is rebuilt from ΔPP&E + depreciation when the cash-flow
  tag is custom (Nvidia before 2021); debt is assumed zero in a missing year only when
  interest expense is under 0.5% of revenue; for payment, exchange/data, broker and
  software companies with no cost-of-sales line, gross profit = revenue. Every fallback
  is counted in a `flag_*` column.
* **Multi-class share counts.** Visa and Berkshire report shares only by class, so the
  $1 test is n/a for them.
* **Prices** come from Yahoo's public chart endpoint (unofficial; may change).

## Phase 2: valuation rules

* Owner earnings = net income + D&A − maintenance CapEx, with maintenance CapEx ≈ depreciation (capped at total CapEx).
* Base = 3-year average owner earnings. Growth = lower of revenue and owner-earnings CAGR over ~7 years, clipped to 0–10%.
* 10 years of growth, then 2.5% terminal growth, discounted at the higher of 10% and the 10-year Treasury. Net cash added.
* Backtest: each month, market cap vs the value computed from the last 10-K known ~90 days after year end. Forward returns include dividends and are compared with SPY.
* Caveat: XBRL values are the latest filed, so restatements leak a little hindsight into older years.

## Phase 3: buy rule

Margin of safety needed below intrinsic value: wide moat 25%, narrow 40%, +10 points if the moat is eroding, no moat = no buy.
`buyback_timing_vs_value` is the buyback-weighted percentile of each year's discount to value minus 0.5: positive means
management bought more in years the stock was cheap (one of the spec's capital-allocation tests, computed rather than read).

The assessments in `results/phase3_assessments/` were a first pass written in the build session from targeted 10-K excerpts
(no API key was available there). Running `run_phase3.py` with credentials replaces them with full-filing reads.

## Out-of-sample backtest

`run_backtest.py --as-of YYYY-MM-DD` rebuilds the index on that date from `data/sp500_historical_components.csv`
(github.com/fja05680/sp500), maps old tickers to SEC CIKs (`data/legacy_ticker_ciks.json` for delisted ones),
screens using only filings made by then, and compares forward returns with SPY. Results: `results/backtest_summary.md`.
So far the screen alone has matched, not beaten, the market; see that file before trusting any buy signal.

## Paper portfolio (forward test)

Quarterly picks live in `paper/picks_*.json`, committed before results are known. `python run_paper.py` prices every batch against SPY and writes `paper/performance.md`. Past picks are never edited.

## Small-cap screens (run_smallcap.py)

Tests Buffett's "small money can earn more" idea across every SEC filer, not just the S&P 500: Graham net-nets (market cap below current assets minus all liabilities) and small quality companies (ROE >= 15% three years running, liabilities <= equity, P/E <= 15). Uses SEC XBRL frames so the screen includes companies that later died; companies Yahoo can no longer price are counted and bounded. Result: no reliable edge over SPY or small-cap indexes. See results/smallcap_report.md.

## Partnership engine v2 (run_partnership.py)

Run like the early Buffett Partnership (1956-69), in the Graham & Dodd tradition: code computes haircut NCAV (cash 100%, receivables 80%, inventory 50%, other 0%, minus all liabilities and preferred, per diluted share), cash burn against the margin, debt due vs cash and dilution; an event finder lists tender offers, merger proxies, going-private and spin-off filings from the last 120 days. A fast model runs a six-point kill filter with verbatim quotes; Opus values only the survivors as Generals, Workouts or Hidden assets. Portfolio: Generals/hidden assets up to 8 (15%/10%, max 70%), Workouts up to 4 at 7.5% if expected annualized return after break risk >= 12%, the rest cash. Run from the GitHub Action (job: partnership).
