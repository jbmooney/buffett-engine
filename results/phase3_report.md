# Phase 3 results: moat, management and the buy list

Required margin of safety: wide moat 25%, narrow 40%, plus 10 points if the moat is eroding; no moat means no buy.

Assessed by: Claude Opus 5.5, in-session first pass from 10-K excerpts (re-run run_phase3.py with an API key for the full read)

| Ticker | Moat | Trend | Score | Mgmt candor | Capital allocation | Value/share | Price | Discount | Buy below | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| ADBE | narrow | eroding | 6 | good | good | $402 | $200 | +50% | $201 | BUY |
| QCOM | narrow | eroding | 5 | good | good | $192 | $156 | +19% | $96 | watch: below value, not enough margin |
| UNH | narrow | eroding | 5 | mixed | mixed | $313 | $341 | -9% | $157 | watch: above value |
| PAYX | narrow | stable | 6 | good | mixed | $92 | $107 | -16% | $55 | watch: above value |
| MSFT | wide | stable | 9 | good | mixed | $341 | $425 | -25% | $256 | watch: above value |
| AMAT | narrow | stable | 7 | mixed | good | $242 | $304 | -25% | $145 | watch: above value |
| JKHY | wide | stable | 8 | good | good | $114 | $148 | -30% | $86 | watch: above value |
| ROL | narrow | stable | 6 | good | good | $27 | $36 | -37% | $16 | watch: above value |
| META | wide | stable | 7 | mixed | mixed | $487 | $675 | -38% | $366 | watch: above value |
| GRMN | narrow | stable | 6 | mixed | good | $191 | $273 | -43% | $114 | watch: above value |
| ADP | wide | stable | 8 | good | good | $205 | $304 | -48% | $154 | watch: above value |
| V | wide | stable | 9 | mixed | good | $261 | $420 | -61% | $196 | watch: above value |
| NVDA | narrow | stable | 7 | good | mixed | $73 | $122 | -67% | $44 | watch: above value |
| LRCX | narrow | stable | 7 | mixed | mixed | $105 | $184 | -74% | $63 | watch: above value |
| AAPL | wide | stable | 8 | mixed | mixed | $172 | $327 | -90% | $129 | watch: above value |
| KLAC | wide | stable | 8 | mixed | good | $69 | $141 | -105% | $51 | watch: above value |
| VRTX | wide | stable | 7 | good | mixed | $239 | $524 | -119% | $179 | watch: above value |
| NTAP | narrow | stable | 5 | mixed | mixed | $75 | $178 | -136% | $45 | watch: above value |
| IDXX | wide | stable | 8 | good | good | $278 | $700 | -151% | $209 | watch: above value |
| MTD | wide | stable | 8 | mixed | mixed | $569 | $1,659 | -192% | $427 | watch: above value |
| MA | wide | stable | 9 | mixed | good | $187 | $644 | -244% | $141 | watch: above value |
| CSCO | narrow | eroding | 5 | good | mixed | $34 | $121 | -250% | $17 | watch: above value |
| ANET | narrow | stable | 6 | mixed | good | $55 | $203 | -271% | $33 | watch: above value |
| TER | narrow | stable | 5 | mixed | mixed | $59 | $234 | -295% | $36 | watch: above value |
| TXN | narrow | stable | 7 | good | good | $65 | $272 | -322% | $39 | watch: above value |

## Moat sources and red flags

- **ADBE**: switching_costs (moderate). Red flags: Stock comp ~27% of net income.
- **QCOM**: intangible_assets (moderate). Red flags: Stock comp ~25% of net income.
- **UNH**: cost_advantages (moderate). Red flags: Goodwill ~2.3x.
- **PAYX**: switching_costs (moderate). Red flags: Goodwill up ~6x (Paycor).
- **MSFT**: switching_costs (strong), network_effects (moderate). Red flags: Goodwill ~2.4x (Activision).
- **AMAT**: cost_advantages (moderate), switching_costs (moderate).
- **JKHY**: switching_costs (strong), switching_costs (strong).
- **ROL**: cost_advantages (moderate). Red flags: Goodwill up ~4x from acquisitions.
- **META**: network_effects (strong). Red flags: Stock comp ~27% of net income.
- **GRMN**: intangible_assets (moderate).
- **ADP**: switching_costs (strong), cost_advantages (moderate).
- **V**: network_effects (strong), intangible_assets (strong).
- **NVDA**: network_effects (strong), switching_costs (moderate). Red flags: Stock comp ~14% of net income; Goodwill up >30x (small base).
- **LRCX**: switching_costs (moderate), intangible_assets (moderate).
- **AAPL**: switching_costs (strong), intangible_assets (strong).
- **KLAC**: switching_costs (strong), intangible_assets (moderate). Red flags: Goodwill up ~4x over the decade (Orbotech).
- **VRTX**: intangible_assets (strong). Red flags: Goodwill up ~20x; Stock comp ~17% of net income; Acquired IPR&D charges.
- **NTAP**: switching_costs (moderate). Red flags: Stock comp ~29% of net income.
- **IDXX**: switching_costs (strong), intangible_assets (moderate).
- **MTD**: switching_costs (strong), intangible_assets (moderate). Red flags: Negative/low equity from buybacks.
- **MA**: network_effects (strong). Red flags: Goodwill up ~4x from services acquisitions.
- **CSCO**: switching_costs (moderate). Red flags: Goodwill ~2x; Stock comp ~18% of net income.
- **ANET**: switching_costs (moderate). Red flags: Stock comp ~17% of net income.
- **TER**: none rated moderate+.
- **TXN**: cost_advantages (strong), switching_costs (moderate).
