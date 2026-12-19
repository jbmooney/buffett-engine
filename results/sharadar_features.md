# What predicted a Partnership candidate's next 12 months (Sharadar 2017-2026)

31,679 candidate-months, monthly 2017-01 to 2025-11, survivorship-free (delisted names valued at the acquisition price, or half the last trade for other delistings). Within each month the candidates are split into fifths by the feature; the table compares the top fifth with the bottom fifth. Medians matter most: means are pulled up by a few multi-baggers.

| Feature | Comparison | Top ahead (years) | Median top | Median bottom | Mean top | Mean bottom | Lost >30% top | Lost >30% bottom |
|---|---|---|---|---|---|---|---|---|
| p_ncav | top vs bottom fifth | 5/9 | -5.7% | -13.0% | +6.8% | +34.9% | 27% | 38% |
| pb | top vs bottom fifth | 7/9 | +5.5% | -5.4% | +15.2% | +31.8% | 17% | 35% |
| ocf_yield | top vs bottom fifth | 6/9 | +1.0% | -1.9% | +24.0% | +33.1% | 28% | 31% |
| buyback_yield | top vs bottom fifth | 7/9 | +3.8% | -1.1% | +27.1% | +22.0% | 22% | 29% |
| div_yield | top vs bottom fifth | 5/9 | +0.1% | +0.5% | +8.5% | +26.2% | 20% | 30% |
| dilution | top vs bottom fifth | 0/9 | -4.5% | +6.6% | +15.9% | +30.7% | 32% | 18% |
| mcap | top vs bottom fifth | 8/9 | +5.2% | -12.3% | +17.6% | +25.0% | 16% | 39% |
| liquidity | top vs bottom fifth | 4/9 | +2.7% | +3.6% | +22.0% | +24.6% | 23% | 25% |
| past12m | top vs bottom fifth | 7/9 | +7.5% | -12.3% | +21.4% | +29.7% | 16% | 40% |
| flagged | not flagged vs flagged |  | +5.9% | -3.2% | +18.0% | +26.0% | 19% | 30% |
| cash_to_mcap | top vs bottom fifth | 3/9 | -2.5% | +1.1% | +34.3% | +17.1% | 33% | 21% |
| debt_to_mcap | top vs bottom fifth | 2/9 | -1.4% | +5.4% | +33.9% | +15.4% | 33% | 17% |
| trap_score | top vs bottom fifth | 8/9 | +6.7% | -8.2% | +16.1% | +22.2% | 16% | 35% |
| trap_score_momentum | top vs bottom fifth | 9/9 | +8.1% | -11.5% | +18.0% | +24.2% | 14% | 37% |
| cheapness | top vs bottom fifth | 4/9 | -12.3% | -5.7% | +35.0% | +6.8% | 38% | 27% |

## Reading

- `trap_score` is the live ordering in run_partnership.py: size + low dilution + buybacks, minus one for a code flag. It decides which kill-filter survivors the analyst reads first (only the first MAX_ANALYST are read). Adopted before launch, v1.1.
- `trap_score_momentum` adds the past 12-month return. It splits a little better but is not used: momentum is a different philosophy, and a rule change would go through a shadow sleeve first.
- `cheapness` (lowest price to NCAV first, the old ordering) has the highest mean but the worst median: lottery tickets.
- These are within-candidate rankings, not a strategy return. The AI reads sit on top.
