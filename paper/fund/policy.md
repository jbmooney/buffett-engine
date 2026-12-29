# Buffett Engine Fund: rules (engine v1.0)

Read `GROUND_RULES.md` first: it says how the fund should be judged.

A three-year paper exercise: $100,000 run strictly by the Buffett Engine from the close of
**21 December 2026** to **20 December 2029**, with a weekly email on what the engine saw and did.
It was planned for 12 months and extended on 18 Dec 2026, before launch. Checkpoints: a full report each
December; December 2028 is the first point at which the real-money bar in `IMPROVEMENT.md` can be met.
The point is not the return of one year. It is to find out, honestly and without hindsight,
which parts of the engine work, and to improve them until the engine earns real money (see `IMPROVEMENT.md`).

## One pool of money

The fund is one pool, run the way the Buffett Partnership was: every idea the engine finds competes for
the same cash, and whatever is not used is held in SPY (from v1.3; T-bills before). Nothing is reserved for any part of the engine,
so when the small-cap read finds bargains and the Partnership run finds none (or the other way round),
the money goes where the ideas are.

| Kind | What it is | Limits |
|---|---|---|
| Generals | Cheap against a conservative value: small-cap deep-read buys, Graham generals, hidden-asset plays | Up to 8 positions and 70% of the fund. Small-cap picks go in at 10% each; Partnership picks at the weight its run gives (15% for its two best, 10% otherwise) |
| Workouts | Mergers, tenders, spin-offs, liquidations with a timetable | Up to 4 at 7.5% each, at most 30%; while fewer than 4 generals are held, up to 8 and 60% (workouts stand in for cash, as in the Partnership). Only if the expected annual return after break risk and the stock's own trading costs is at least 12% |
| SPY (idle money; T-bills before v1.3) | Everything else | No limit. Nothing is forced |

Ideas come from two parts of the engine, and each position keeps its source, so the weekly report shows
how much money each part has put to work and what it earned on it:

| Source | Picks file | Refreshed |
|---|---|---|
| Small-cap deep read | `paper/picks_smallcap_*.json` | each April, after 10-K season |
| Partnership run | `paper/picks_partnership_*.json` | the 2nd of each month |

When the pool is full, a new idea waits (it is not bought later at a better-known price; it simply
isn't bought). Ranking ideas from both sources against each other when there is too little room is
backlog item 26.

The fund as a whole is compared with SPY, IWM, IWC (micro caps), Berkshire Hathaway, T-bills, and
SPY and IWM each mixed with T-bills in the fund's own idle share, and the same fund with idle money in T-bills.

The S&P 500 quality picks (`paper/picks_YYYY-QN.json`) are **not funded**. Two reviews before launch
pointed out that the survivorship-free backtest found no edge there (the screen matched the market, and
"cheap" large caps were mostly value traps), and that the picks were Claude's judgment rather than the
engine's own buy list. They stay on paper as a shadow, tracked by `run_paper.py` and the scorecard.

**Trading costs** depend on how much a stock trades (30-day average dollar volume): 0.5% a trade above
$5M a day, 1% for $1-5M, 2% below $1M. The fund does not buy a stock trading under $250k a day, or an
order larger than 10% of a day's trading, because those returns could not be had with real money.

## How trades happen

* A new picks file adds its names at their target weights while the pool has room and cash.
* Every order fills at the **close of the first trading day after the order is made**, and an order is
  never dated before the git commit that brought in its picks file or exit line. Nothing is ever
  bought at a price that was already known when the decision was made.
* Money that is not in a pick sits in SPY (total return) from v1.3 (20 Dec 2026, Jonathan's choice before launch); the report also shows the same fund with that money in T-bills (BIL). Dividends and distributions are
  reinvested in the position that paid them, and splits are handled (total-return prices).
* Taxes are ignored. Trading costs cover commissions, spreads and price impact.

## When the engine sells

1. **Engine value reached.** Small caps sell at the engine's base value; Partnership generals and
   hidden-asset plays sell at the conservative value. Checked at each Friday close, sold at the next close.
2. **Two years.** A general that has not reached its value after two years is sold (Buffett's rule).
   A new picks file only adds names: holdings leave through these rules, never because a later file
   does not list them again.
3. **Deal done or delisted.** A holding with no price for 10 trading days is cashed out at its last price.
4. **Thesis broken.** In the weekly review, Claude reads every new 8-K (with its exhibits), 10-Q, 10-K,
   earnings release and deal filing of each holding. A holding is sold only when the fact its valuation rests on is no longer true: a merger
   terminated, an asset sale collapsed, a restatement or fraud, a going-concern warning, or new shares
   diluting holders by more than 20%. A falling price alone is never a reason. Each such sale is a line in
   `manual_exits.csv` with a link to the filing, so every judgement call is on the record.

Workouts are held until the deal closes or breaks.

## Check first: every decision rests on the newest filings (v1.4, 24 Dec 2026)

Jonathan's standing rule (24 Dec 2026): "everything has to be checked before things are decided. Not
just this time." The 17 Dec small-cap picks were valued from annual reports up to ten months old, and
eGain's earnings guidance, published before the pick, already contradicted its thesis. From v1.4:

* **Buys.** A pick records `read_through`, the filing date of the newest report its reader saw. Both
  readers are given the newest 10-K or 10-Q, the newest earnings release *with its press-release
  exhibit* (results and guidance) and the later 8-Ks (`buffett/freshness.py`). The fund buys only if no
  10-K, 10-Q or earnings release was filed after `read_through` and up to the fill day. A pick without
  `read_through`, or a company whose filing list can't be fetched, is not bought; the report lists it
  under "Waiting on a check of the newest filings".
* **Values and sells.** A holding's value is re-checked whenever the company files a new 10-K, 10-Q or
  earnings release. The weekly review reads it and adds a line to `value_checks.csv` (date, new low and
  base values, price, `read_through`, verdict and the facts behind it). Picks are never edited; the
  latest check replaces the pick's values from its own date. A value-based sale waits while a holding's
  value has not been re-checked against its newest report. Time limits (two years) and cash-outs of
  stocks with no price still apply as before.
* **Holds and thesis breaks.** The weekly review reads every new filing before deciding to hold or sell,
  and says in the journal which filings it read. If a filing can't be fetched or read, the decision
  waits and the journal says so.
* **Rule changes.** Every proposal at a quarterly review states which filings and data it was checked
  against, and an outside analysis is checked against the filings before any of its numbers are used.

### Every filing, every stock (v1.5, 24 Dec 2026)

Jonathan, 24 Dec 2026: "I want every filling read. Accurate decisions can't be made without accurate
data", and "not just these four ... E.V.E.R.Y. stock." v1.4 still let a decision rest on the newest
10-K, 10-Q and earnings release alone: the CEO of Safehold sold 255,000 shares on 21-23 Dec, as the
fund was buying, and nothing in the engine read insider forms. From v1.5:

* **What counts.** Every filing of every form the company files, or that is filed about it (insider
  Forms 3/4/5 and 144, Schedules 13D/13G, proxies, prospectuses, registration statements, tender and
  merger documents, NT late-filing notices, amendments), with every exhibit and every page, including
  annual reports that come only as a PDF.
* **The reading ledger.** `paper/reads.csv` (add-only, `buffett/reads.py`) has one line per filing read:
  accession number, who read it, scope, a summary and its effect on the value or thesis. Scope is
  `parsed` (insider, 144 and passive 13G forms, read field by field with footnotes by
  `buffett/ownership.py`), `full` (every document read), or `partial: <what was read>`. A partial read
  is written down honestly but does not count.
* **The gate.** From `every_filing_from` in `config.json`, a buy, a value-based sale or a value change
  waits while any filing of the stock filed since its last value check is not read in full or parsed
  (`freshness.stale_reason(..., every_filing=True)`). Activist 13Ds are parsed but must also be read in
  full, because their plans are in prose.
* **Every stock.** Jonathan chose on 24 Dec 2026 (card) to read every new filing of all ~4,300 universe
  stocks, once, and to read a stock's past year once when a screen first looks at it: "How can an
  accurate decision be made with incomplete data?" `run_daily_reader.py` does it each business day
  (insider forms parsed free, everything else read in full by Haiku; ledger in `paper/reader/ledger/`,
  caps $6 a run and $60 a month). For fund holdings and candidates the AI read is a first pass: the
  weekly review and the morning task read those filings in full themselves before any decision. Shadow
  sleeves are rule tests and are not gated, but their holdings' filings are read like every other stock's.

## Circle of competence (29 Dec 2026)

When a stock looks interesting, the nightly session studies the whole business and files it under `knowledge/`
(method: `knowledge/METHOD.md`). These files inform; they do not trade. A valuation call in one is not a buy or a
sell, and every rule on this page still applies. Whether a buy should first need a finished file is a rule
change, to be decided at the quarterly review of 14 March 2027.

## What runs when

| When | What | Where |
|---|---|---|
| Fridays, after the close | Fill orders, apply sell rules, mark to market, list new filings, write `report.md` | GitHub Actions (`fund.yml`) |
| Saturdays, 8:34 AM Toronto | Read the week's filings, decide thesis breaks, write the journal, email the summary | Claude scheduled task |
| First Saturday of January and July | Partner letter in the style of Buffett's (`letters/`), emailed separately | Claude scheduled task |
| 2nd of each month | Partnership engine run (about $25 of API credit) | GitHub Actions (`fund.yml`) |
| 14 Mar/Jun/Sep/Dec | Quarterly engine review with an independent Fable review (and new shadow quality picks) | Claude scheduled task |
| 20 April | Small-cap deep read (about $45) | GitHub Actions (`deepread.yml`) |

## Changing the rules

Rules change only at a quarterly review, never mid-quarter, and every change is logged in
`IMPROVEMENT.md` with its reason and evidence and a new engine version number. Past trades are never edited.
