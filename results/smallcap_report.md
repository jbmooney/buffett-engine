# Small-cap Buffett screens: backtest across every SEC filer

Formed each 30 June 2011-2025, held 12 months, equal weight, dividends included. Fundamentals from SEC XBRL frames (every filer, including companies that later died), using only figures at least 90 days old. Prices from Yahoo.

## Compound annual return

| Strategy | Priced picks only | Missing picks at 0% | Missing picks at -100% (extreme) |
|---|---|---|---|
| Net-nets (market cap < NCAV) | +7.7% | +6.9% | -55.7% |
| Small quality (ROE >=15% x3, P/E <=15) | +8.4% | +7.4% | -38.5% |
| Deep net-nets (< 2/3 NCAV) | -1.7% | | |
| Profitable net-nets (net income > 0) | -3.8% | | |
| Net-nets, US-based only | +14.1% | | |
| Small quality, US-based only | +14.8% | | |
| S&P 500 (SPY) | +14.2% | | |
| Russell 2000 (small caps) (IWM) | +10.5% | | |
| Micro-cap index (IWC) | +10.9% | | |

Recent years only (2022-2025), where few picks are missing: net-nets +13.3%, small quality +17.1%, SPY +20.2%, IWM +16.9%, IWC +19.2%.

## What it says

- **No reliable edge.** None of the screens beat the S&P 500 over 2011-2025, and none beat the small-cap indexes once the missing companies are counted.
- **Today's net-nets aren't Buffett's cigar butts.** Most are cash-burning biotechs and Chinese-listed companies, not cheap, profitable businesses. Chinese-based net-nets lost money on average, and the profitable net-nets did worst of all.
- **US-only versions roughly matched SPY** (+14.1% and +14.8% vs +14.2%). That's with tiny samples (often 5-15 stocks), huge swings (net-nets fell 59% in 2021-22), and survivor-flattered numbers.
- **The swings are brutal.** In most years the median net-net lost money, and a few big winners carried the average.
- Buffett's 50%-a-year claim depended on finding things a screen can't see: obscure securities, special situations, and his own judgment on each one.

## Year by year (12 months from 30 June)

| Year | Net-nets (n) | median | lost >90% | missing | Quality (n) | missing | SPY | IWM | IWC |
|---|---|---|---|---|---|---|---|---|---|
| 2011 | -32.9% (4.0) | -36.0% | +0.0% | 12.0 | n/a (0.0) | 0.0 | +5.3% | -2.0% | -0.7% |
| 2012 | +29.3% (28.0) | +18.1% | +0.0% | 57.0 | +24.0% (6.0) | 14.0 | +20.5% | +23.8% | +25.3% |
| 2013 | +25.2% (21.0) | +16.6% | +0.0% | 57.0 | -13.9% (6.0) | 15.0 | +24.4% | +24.1% | +24.7% |
| 2014 | +5.8% (15.0) | -3.3% | +0.0% | 49.0 | +31.2% (2.0) | 4.0 | +7.2% | +6.5% | +8.5% |
| 2015 | -9.9% (15.0) | -20.6% | +0.0% | 33.0 | -29.5% (2.0) | 7.0 | +4.0% | -6.6% | -12.0% |
| 2016 | +51.1% (14.0) | +42.3% | +0.0% | 38.0 | +36.4% (5.0) | 4.0 | +17.8% | +24.4% | +27.3% |
| 2017 | +21.0% (13.0) | -5.7% | +0.0% | 39.0 | +13.3% (6.0) | 2.0 | +14.3% | +17.7% | +20.1% |
| 2018 | -7.5% (16.0) | -32.3% | +0.0% | 37.0 | -2.9% (7.0) | 5.0 | +10.1% | -3.5% | -10.7% |
| 2019 | +45.4% (26.0) | -2.2% | +0.0% | 21.0 | +3.9% (7.0) | 2.0 | +7.3% | -6.6% | -5.0% |
| 2020 | +78.9% (25.0) | +65.3% | +0.0% | 16.0 | +43.8% (4.0) | 1.0 | +40.9% | +61.9% | +76.3% |
| 2021 | -59.3% (16.0) | -67.4% | +12.5% | 23.0 | -25.3% (7.0) | 0.0 | -10.6% | -25.4% | -31.2% |
| 2022 | -12.4% (60.0) | -18.0% | +3.3% | 16.0 | +15.9% (7.0) | 1.0 | +19.4% | +12.4% | +6.5% |
| 2023 | +3.3% (67.0) | -23.9% | +1.5% | 35.0 | -17.2% (5.0) | 4.0 | +24.5% | +9.8% | +5.6% |
| 2024 | -0.4% (79.0) | -20.4% | +0.0% | 20.0 | +10.7% (18.0) | 3.0 | +14.9% | +7.6% | +13.2% |
| 2025 | +83.1% (70.0) | +10.1% | +7.1% | 12.0 | +77.1% (16.0) | 2.0 | +22.2% | +40.7% | +58.5% |
| 2026* | -29.6% (50.0) | -31.8% | +4.0% | 4.0 | +2.6% (11.0) | 0.0 | -6.4% | -11.5% | -17.7% |

\* 2026: June to today only, not in the compound figures.

## Caveats

- **Missing companies.** Yahoo only prices tickers that still exist, so companies that later delisted or were bought out cannot be priced. 'missing' counts the ones that would probably have passed (judged on last year's public float). The two right-hand columns bound their effect.
- **Trading costs are not included.** Many net-nets trade only a few thousand dollars a day; real buy/sell spreads of 2-5% a year would come off these returns.
- **Yahoo microcap prices** sometimes contain bad ticks; medians are shown alongside means.
- Banks and insurers do not report current assets, so they never qualify as net-nets.
