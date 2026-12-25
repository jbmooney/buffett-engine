# AI filing reader: trial plan (no API calls yet)

- Stocks: 73 with text filings, of 75 chosen (73 read; the rest had only insider/ownership forms, which the free parser reads).
- Text filings: 395, sent as 520 parts (longest filing 1,890,337 characters). Nothing truncated.
- Forms: 8-K 172, 10-Q 64, 425 54, DEFA14A 20, 10-K 14, DEF 14A 11, ARS 9, 8-K/A 6, 424B5 6, S-3ASR 5, S-8 5, 424B7 3, FWP 3, 424B3 2, EFFECT 2, PRE 14A 2, 13F-HR 2, S-4/A 2, SC TO-T/A 2, DEFR14A 1, S-1 1, 25-NSE 1, 13F-NT 1, S-4 1, SC TO-T 1, DEFM14A 1, DFAN14A 1, 8-A12B 1, 8-A12B/A 1, CERT 1.
- Estimated input 17.89M tokens; estimated cost $1.09 with claude-haiku-5-5 on the Batch API ($0.0028 per filing). The run refuses if the estimate is above $1.10.
- No backtest, so no look-ahead risk: these are live filings up to 24 Dec 2026.
