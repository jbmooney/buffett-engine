# Redline pilot results (Stage 2, 200 blinded 10-K diffs, 2017-2020)

- Answers: 200 of 200 (failed or refused: 0). Tokens in 2,579,440, out 51,611; cost about $0.14.
- Quote check: 401 of 405 quotes found verbatim in the diff (99%); answers with every quote found: 98%; answers with a non-zero field but no quote: 0.
- Marked boilerplate only: 19%.

| Field | Mean | Share non-zero | -1 / 0 / +1 |
|---|---|---|---|
| new_existential_risks | 0.18 | 17% | |
| risks_removed | 0.62 | 30% | |
| pricing_power_shift | -0.03 | 42% | 45 / 115 / 40 |
| capacity_or_demand_inflection | -0.14 | 42% | 56 / 115 / 29 |
| guidance_or_tone_shift | -0.12 | 36% | 48 / 128 / 24 |

Agreement with the free measures (Spearman):

- new_existential_risks vs 1 - Jaccard (whole 10-K): +0.00; vs risk-factor length change: +0.01
- risks_removed vs 1 - Jaccard (whole 10-K): +0.13; vs risk-factor length change: -0.08
- guidance_or_tone_shift vs 1 - Jaccard (whole 10-K): -0.14; vs risk-factor length change: -0.21

Manual spot-check of 20 random answers: see results/redline_pilot_spotcheck.md (written by hand after this run).
