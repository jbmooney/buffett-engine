# Redline Stage 3: leak audit of the inputs (written before dispatch)

- Requests: 6691 pairs of consecutive 10-Ks, filed 2017-01-10 to 2025-11-26 (by year: 2017: 879, 2018: 870, 2019: 821, 2020: 820, 2022: 877, 2023: 858, 2024: 804, 2025: 762).
- Each request holds only sentences added to or removed from Item 1A and Item 7 (normalised so a rolled-forward date is not a change), fuzzy-matched (a sentence whose word set is 80%+ the same as one in the other year counts as unchanged), capped at 1,700 words of risk factors and 1,300 of MD&A a side (2,000 and 1,500 in the pilot).
- Blinding: company name (core words), its first distinctive word and the ticker replaced; every year 1980-2049 and "fiscal 'NN" replaced with [YEAR]; requests shuffled.
- Requests still containing a 4-digit year: 0; the ticker: 0; the first word of the company name as a name (Title or CAPS): 0.
- Residual identifiers that cannot be stripped mechanically: product, drug and place names, and events that date a filing (COVID-19 in 2020 filings, tax reform in 2017-18). The model is told not to guess the company and is never asked for a view on the stock, only for counts and flags with quotes.
- Outcome data (prices, returns, later filings) are not in any request.
- Point in time: each pair is the 10-K and the one filed 270-460 days before it; both were public on the later filing date. Returns will only ever be measured from the first close after that date.
- Model claude-haiku-5-5, Batch API, effort low, max 3,000 output tokens. Estimated input 78.91M tokens. Estimated cost $4.95 (at $0.10/$0.50 per million, half price in batch); within the $5 approved.
- Hindsight: the model's training data runs past 2025, so it may know how some companies fared. It is never told who the company is or asked about the stock, and the features are counts and flags tied to quotes; still, a win on 2022-2025 is read as a reason to run a forward shadow, not as proof.
