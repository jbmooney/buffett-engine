# Redline pilot: manual spot-check of 20 random answers (seed 7)

Read by Claude on 20 Dec 2026 against each blinded diff. "Right" means the flag matches the field's definition
and the quote supports it.

| Answer | Verdict | Note |
|---|---|---|
| rl-082 | Right | Real deleted risks; capacity +1 (expanding event capacity) fits. Tone +1 rests on promotional wording. Proper noun ("Kentucky Derby") identifies the company |
| rl-038 | Wrong | Pricing +1 from "favorable product mix": mix is not pricing |
| rl-101 | Right | Cautious transition language, tone -1 |
| rl-166 | Wrong | Cyber-incident lawsuits counted as an existential risk; selling restaurants (refranchising) counted as idle capacity |
| rl-012 | Right | Boilerplate only, no flags |
| rl-137 | Right | Boilerplate only, no flags |
| rl-018 | Right | 1% price increase, pricing +1 (weak) |
| rl-024 | Right | Pandemic restructuring and cautious outlook |
| rl-093 | Right | No flags |
| rl-149 | Wrong | Tariffs counted as existential; "offsetting cost increases" counted as pricing power |
| rl-014 | Right | Lower coal price realisations, pricing -1 |
| rl-129 | Right | Yield/pricing initiatives +1; credit-default risk really deleted |
| rl-054 | Right | Price +4%, plant restart for demand, confident outlook |
| rl-009 | Wrong | Generic dealer-financing risk counted as existential |
| rl-022 | Right | Multi-year low selling prices |
| rl-111 | Right | Sales down, workforce cuts, flat-to-down guidance |
| rl-107 | Right | Deleted risks are real deletions |
| rl-017 | Right | Ad revenue hit, workforce cuts, cautious |
| rl-061 | Right | Restructuring with layoffs |
| rl-023 | Partly | Pricing -1 fits; closing dealerships counted as idle capacity is a stretch |

**Result: 15 right, 1 partly, 4 wrong.** Quotes are real (99% found verbatim), so the model does not invent text.
Its errors are about definitions: `new_existential_risks` is over-counted (3 of the 4 non-zero cases in the sample
are ordinary risks: lawsuits, tariffs, dealer financing), and "pricing power" sometimes picks up mix or cost
offsets. The three directional fields are mostly right.

**Fixes before any Stage 3 run:** tighten the existential definition to an explicit list (going-concern doubt,
covenant breach or waiver, inability to refinance a named maturity, delisting notice, SEC/DOJ investigation of
the company) and say "lawsuits, tariffs and generic financing risks do not count"; define pricing as the
company's own prices (not mix, not cost offsets); define capacity -1 as layoffs, plant closures or idle
capacity (not asset sales or store disposals).

**Blinding:** proper nouns still identify some companies (Kentucky Derby, Australian newspapers, JanSan). The
extractor is never asked about the stock, so this matters only if it changes the counts; it is disclosed in the
leak audit.
