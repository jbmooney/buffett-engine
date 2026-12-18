# Buffett Engine Fund: rules (engine v1.0)

Read `GROUND_RULES.md` first: it says how the fund should be judged.

A three-year paper exercise: $100,000 run strictly by the Buffett Engine from the close of
**21 December 2026** to **20 December 2029**, with a weekly email on what the engine saw and did.
It was planned for 12 months and extended on 18 Dec 2026, before launch. Checkpoints: a full report each
December; December 2028 is the first point at which the real-money bar in `IMPROVEMENT.md` can be met.
The point is not the return of one year. It is to find out, honestly and without hindsight,
which parts of the engine work, and to improve them until the engine earns real money (see `IMPROVEMENT.md`).

## Money and sleeves

The fund is split into two equal sleeves, the parts of the engine where an edge is plausible: small and
odd companies that big investors can't buy and nobody has time to read. The split stays fixed for each
year (it can change only at the December checkpoint, by a logged rule change), so a sleeve that does
well is not rewarded with more money after the fact (that would be hindsight).

| Sleeve | Picks come from | Benchmark |
|---|---|---|
| Small-cap deep read ($50,000) | `paper/picks_smallcap_*.json`, refreshed each April after 10-K season | IWM, IWC |
| Partnership ($50,000) | `paper/picks_partnership_*.json`, a new run on the 2nd of each month | IWM, T-bills |

The fund as a whole is compared with SPY, IWM, IWC (micro caps), Berkshire Hathaway, T-bills, and
SPY and IWM each mixed with T-bills in the fund's own cash share.

The S&P 500 quality picks (`paper/picks_YYYY-QN.json`) are **not funded**. Two reviews before launch
pointed out that the survivorship-free backtest found no edge there (the screen matched the market, and
"cheap" large caps were mostly value traps), and that the picks were Claude's judgment rather than the
engine's own buy list. They stay on paper as a shadow, tracked by `run_paper.py` and the scorecard.

**Trading costs** depend on how much a stock trades (30-day average dollar volume): 0.5% a trade above
$5M a day, 1% for $1-5M, 2% below $1M. The fund does not buy a stock trading under $250k a day, or an
order larger than 10% of a day's trading, because those returns could not be had with real money.

## How trades happen

* A new picks file for a sleeve rebalances that sleeve to the file's target weights: names that left are
  sold, new names bought, others trimmed or topped up when they are more than 2% of the sleeve off target.
* Every order fills at the **close of the first trading day after the order is made**, and an order is
  never dated before the git commit that brought in its picks file or exit line. Nothing is ever
  bought at a price that was already known when the decision was made.
* Cash that is not invested sits in T-bills (BIL total return). Dividends and distributions are
  reinvested in the position that paid them, and splits are handled (total-return prices).
* Taxes are ignored. Trading costs cover commissions, spreads and price impact.

## When the engine sells

1. **Engine value reached.** Small caps sell at the engine's base value; Partnership generals and
   hidden-asset plays sell at the conservative value. Checked at each Friday close, sold at the next close.
2. **New picks.** A name the new small-cap picks file no longer holds is sold. Partnership files
   only add names: its holdings leave through rules 1, 3 and 4, or after two years for generals and hidden assets.
3. **Deal done or delisted.** A holding with no price for 10 trading days is cashed out at its last price.
4. **Thesis broken.** In the weekly review, Claude reads every new 8-K, 10-Q and deal filing of each
   holding. A holding is sold only when the fact its valuation rests on is no longer true: a merger
   terminated, an asset sale collapsed, a restatement or fraud, a going-concern warning, or new shares
   diluting holders by more than 20%. A falling price alone is never a reason. Each such sale is a line in
   `manual_exits.csv` with a link to the filing, so every judgement call is on the record.

Workouts are held until the deal closes or breaks.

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
