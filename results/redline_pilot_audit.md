# Redline pilot: leak audit of the inputs (written before dispatch)

- Requests: 200 pairs of consecutive 10-Ks, filed 2017-02-13 to 2020-11-23 (train years only; by year: 2017: 57, 2018: 52, 2019: 44, 2020: 47). Nothing from the sealed 2022-2025 window is sent.
- Each request holds only sentences added to or removed from Item 1A and Item 7 (normalised so a rolled-forward date is not a change), fuzzy-matched (a sentence whose word set is 80%+ the same as one in the other year counts as unchanged), capped at 2,000 words of risk factors and 1,500 of MD&A a side.
- Blinding: company name (core words), its first distinctive word and the ticker replaced; every year 1980-2049 and "fiscal 'NN" replaced with [YEAR]; requests shuffled.
- Requests still containing a 4-digit year: 0; the ticker: 0; the first word of the company name as a name (Title or CAPS): 0.
- Residual identifiers that cannot be stripped mechanically: product, drug and place names, and events that date a filing (COVID-19 in 2020 filings, tax reform in 2017-18). The model is told not to guess the company and is never asked for a view on the stock, only for counts and flags with quotes.
- Outcome data (prices, returns, later filings) are not in any request.
- Point in time: each pair is the 10-K and the one filed 270-460 days before it; both were public on the later filing date. Returns will only ever be measured from the first close after that date.
- Model claude-haiku-5-5, Batch API, effort low, max 3,000 output tokens. Estimated input 1.69M tokens. Estimated cost $0.11 (at $0.10/$0.50 per million, half price in batch); hard ceiling well under the $1 approved.
