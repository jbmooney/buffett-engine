# Sharadar backtest of the number rules, 2017-01-03 to 2026-12-17

Survivorship-free: every company later delisted, bankrupt or acquired is included. No AI.

## 1. Funnel: 12-month forward returns, averaged over monthly screens

| Set | Avg names | Mean | Median | Lost >30% | Top-10% winners caught | Share of universe | Winner lift |
|---|---|---|---|---|---|---|---|
| candidates | 296 | +18.6% | +6.2% | 24% | 15% | 14% | 1.08x |
| general_unflagged | 2 | +11.4% | +9.4% | 35% | 0% | 0% | 1.44x |
| hidden_asset | 260 | +17.1% | +7.7% | 22% | 12% | 12% | 0.99x |
| near_general | 36 | +28.1% | -7.0% | 40% | 3% | 2% | 1.78x |
| universe | 2,130 | +9.5% | -1.7% | 29% | 100% | 100% | 1.00x |

Winner lift above 1 means the set holds more than its share of the universe's eventual top-10% names.

## 2. Mechanical fund on strict Graham generals (no AI reading)

| | CAGR | Total | Worst drop |
|---|---|---|---|
| Fund (mechanical generals) | +1.2% | +13% | -45% |
| SPY | +14.1% | +272% | -34% |
| IWM | +8.3% | +122% | -41% |
| IWC | +7.9% | +114% | -47% |
| BIL | +2.4% | +26% | -0% |

Closed positions: 30; hit rate 40%; average +26.4%; lost >30%: 47%; by reason: {'two': 14, 'reached': 11, 'acquired': 2, 'renamed/moved': 2, 'delisted': 1}
