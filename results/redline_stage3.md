# Stage 3 of "Redline & Catalyst": AI features from blinded 10-K redlines

Haiku 5.5 read 6,691 blinded diffs of consecutive 10-Ks (risk factors and MD&A; added and removed sentences only; names, tickers and years masked) and returned counts and flags with verbatim quotes. Never asked about the stock. Same universe, 45-day freshness, next-close fill, 6-month hold, fund costs, up to 15 names a month as Stage 1. Rules chosen on 2017-2020, three finalists scored once on 2022-2025. Share of the universe with a fresh AI-read 10-K in a month: median 4% (10-Ks cluster in February-March, so most months have few).

## Training years, 2017-2020 (all rules)

| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | Months ahead of base | Years ahead | Lost >30% |
|---|---|---|---|---|---|---|---|---|---|
| free: least-changed 10-K, top fifth (Stage 1 rule, AI-read names) | 47 | 8.4 | +17.9% | +14.6% | +16.7% | +16.9% | 57% | 2/4 | 7% |
| least-changed 10-K, minus AI existential risks | 47 | 7.8 | +17.6% | +14.6% | +16.7% | +16.9% | 60% | 2/4 | 8% |
| AI composite score >= 2 | 41 | 6.9 | +6.6% | +10.3% | +12.3% | +15.2% | 39% | 2/4 | 11% |
| AI composite score >= 1 | 46 | 11.3 | +11.1% | +12.9% | +15.0% | +16.6% | 50% | 1/4 | 9% |
| AI pricing power +1 | 46 | 7.0 | +11.3% | +12.5% | +14.9% | +16.0% | 43% | 2/4 | 8% |
| AI capacity/demand +1 | 46 | 7.0 | +5.1% | +13.9% | +16.0% | +16.5% | 50% | 2/4 | 12% |
| AI tone +1 | 39 | 5.7 | +11.3% | +11.6% | +12.9% | +16.2% | 46% | 2/4 | 10% |
| AI risks removed, none added | 47 | 12.0 | +15.5% | +14.6% | +16.7% | +16.9% | 47% | 2/4 | 10% |
| AI boilerplate only (nothing new) | 46 | 8.2 | +9.2% | +14.8% | +16.8% | +16.9% | 52% | 2/4 | 6% |
| least-changed fifth AND AI score >= 1 | 39 | 5.9 | +15.3% | +4.6% | +6.9% | +13.7% | 64% | 3/4 | 12% |
| ridge model (fitted 2017-2020), top fifth | 47 | 8.5 | +14.4% | +14.6% | +16.7% | +16.9% | 53% | 1/4 | 8% |
| AI-read names, any (control) | 47 | 14.6 | +17.1% | +14.6% | +16.7% | +16.9% | 57% | 2/4 | 7% |

Finalists (best crude information ratio, excluding the free rule and the control): least-changed fifth AND AI score >= 1, least-changed 10-K, minus AI existential risks, AI tone +1.

## Sealed test, 2022 to mid-2025, scored once

| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | Months ahead of base | Years ahead | Lost >30% |
|---|---|---|---|---|---|---|---|---|---|
| least-changed fifth AND AI score >= 1 | 38 | 5.8 | +11.4% | +5.0% | +7.7% | +16.7% | 63% | 3/4 | 7% |
| least-changed 10-K, minus AI existential risks | 41 | 7.8 | +12.5% | +5.0% | +7.6% | +15.6% | 61% | 3/4 | 5% |
| AI tone +1 | 38 | 6.7 | +6.8% | +4.3% | +6.3% | +14.4% | 61% | 2/4 | 5% |
| free: least-changed 10-K, top fifth (Stage 1 rule, AI-read names) | 41 | 8.2 | +12.6% | +5.0% | +7.6% | +15.6% | 61% | 4/4 | 5% |
| AI-read names, any (control) | 41 | 14.5 | +4.8% | +5.0% | +7.6% | +15.6% | 51% | 2/4 | 9% |

| Rule (test years) | Median name | Without the 5 biggest contributors | Top 5 |
|---|---|---|---|
| least-changed fifth AND AI score >= 1 | +0.4% | +4.4% | FTAI, FIVE, USLM, IESC, CSW |
| least-changed 10-K, minus AI existential risks | +0.6% | +9.2% | AD, DOCS, TDS, QNST, SCS |
| AI tone +1 | -0.3% | +1.5% | PRM, MOD, CSW, COTY, AGYS |
| free: least-changed 10-K, top fifth (Stage 1 rule, AI-read names) | +0.9% | +9.7% | AD, DOCS, TDS, QNST, SCS |

Ridge weights (standardised features, fitted on 2017-2020): new_existential_risks -0.005, risks_removed +0.005, pricing_power_shift +0.007, capacity_or_demand_inflection +0.001, guidance_or_tone_shift -0.006, existential_any +0.004, boilerplate +0.006, jac_rank +0.003.

## Leak audit

- Inputs audited before dispatch (results/redline_stage3_audit.md): no years, tickers or company names; no prices or outcomes in any request.
- Each feature is dated by its 10-K's filing date and used only from the next month's first trading day, within 45 days. Returns come from Sharadar prices after that date (survivorship-free).
- Rules and ridge weights used 2017-2020 only; 2022-2025 was scored once after the choice.
- Hindsight: the model may know how some companies did after 2022. Blinding and fact-only questions limit it; a win counts as a reason for a forward shadow, not proof.

## Spot-check of 20 answers with the tightened definitions

Five pilot pairs re-read plus 15 random. 12 right, 4 partly, 4 wrong. The pilot's mix-as-pricing and
tariffs-as-existential errors are gone, but new mistakes appeared: acquisition debt and a foreign antitrust
inquiry were counted as existential, and two answers got the sign wrong (a 40% backlog drop marked +1 for
capacity, a record backlog marked -1 for tone). Quotes stay real (15,500 of 15,573 found verbatim).

## Verdict

The AI features add nothing to the free signal. On the sealed years the free rule (least-changed 10-K) made
+12.6% a year. The best AI variants made the same or less: +12.5% for the free rule minus AI existential risks,
and +11.4% for the free rule plus an AI score of 1 or more. Every AI-only rule trailed the base in training. The
ridge weights are close to zero. Batch cost: $4.48 for 6,691 reads. AI reading of redlines is not taken forward.
The free barely-changed-10-K shadow sleeve keeps running.
