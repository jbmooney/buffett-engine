# Appendix F. What the AI extractor actually wrote

The 40 answers checked by hand (20 from the pilot, 20 from Stage 3), with every field and every quote, so a reviewer can judge the extraction quality directly. Company names, tickers and years were masked in the input. The verdict is Claude's hand check against the blinded diff.

## F1. Pilot (first definitions)

### rl-082: Right

Existential 0, risks removed 4, pricing +0, capacity/demand +1, tone +1, boilerplate only: no.

* **risks_removed**: "The legalization of online real money gaming in the United States and our ability to predict and capitalize on any such legalization may impact our business"
* **risks_removed**: "Our racing business experiences significant seasonal fluctuations in operating results and a decrease in live racing days may adversely impact our business"
* **risks_removed**: "Legislation in various forms to ban indoor tobacco smoking in public places has been enacted or introduced in many states and local jurisdictions"
* **risks_removed**: "In recent years, the prices of new machines have escalated faster than the rate of inflation."
* **capacity_or_demand_inflection**: "to expand the Kentucky Derby capacity and pricing"
* **guidance_or_tone_shift**: "we delivered another year of strong performance while positioning the Company for long-term sustainable value creation"

### rl-038: Wrong

Existential 0, risks removed 0, pricing +1, capacity/demand +0, tone +0, boilerplate only: no.

* **pricing_power_shift**: "The increase in gross profit margin resulted primarily from strong operating leverage, favorable product mix and the impact of operational improvements."

### rl-101: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone -1, boilerplate only: no.

* **guidance_or_tone_shift**: "Regardless of how we manage the transition, our total billings and revenue may be adversely impacted by the transition, particularly when compared to historical periods."

### rl-166: Wrong

Existential 1, risks removed 0, pricing +0, capacity/demand -1, tone +0, boilerplate only: no.

* **new_existential_risks**: "These civil proceedings seek damages and other relief allegedly arising from the cybersecurity incident."
* **capacity_or_demand_inflection**: "The Company completed its plan to reduce its Company-operated restaurant ownership to approximately 5% with the sale of 310 restaurants during [YEAR]."

### rl-012: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### rl-137: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### rl-018: Right

Existential 0, risks removed 0, pricing +1, capacity/demand +0, tone +0, boilerplate only: no.

* **pricing_power_shift**: "Negative drivers of growth were partially offset by a 1.0 percent increase in product pricing."

### rl-024: Right

Existential 0, risks removed 2, pricing +0, capacity/demand -1, tone -1, boilerplate only: no.

* **capacity_or_demand_inflection**: "restructuring efforts are being implemented where necessary to align our cost structure to the new demand levels we experience in the marketplace"
* **guidance_or_tone_shift**: "We anticipate that our production and sales in fiscal [YEAR] will be negatively affected by the economic implications of the pandemic."
* **risks_removed**: "Our results could be impacted by changes in trade agreements or treaties and the imposition of tariffs on our goods exported to other countries."
* **risks_removed**: "Our intellectual property and proprietary information are valuable, and any inability to protect them could adversely affect our business and results of operations; in addition, we may be subject to infringement claims by third parties."

### rl-093: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.


### rl-149: Wrong

Existential 1, risks removed 2, pricing +1, capacity/demand -1, tone +0, boilerplate only: no.

* **new_existential_risks**: "The U.S. originally imposed tariffs of 25% on steel and 10% on aluminum imported from several countries, effective in June [YEAR], which has adversely impacted our input costs."
* **pricing_power_shift**: "We are actively striving to offset increases in the cost of these materials through supplier negotiations, global sourcing initiatives, product re-engineering and parts standardization, and price increases on our products."
* **capacity_or_demand_inflection**: "Our overall manufacturing facility footprint is being reviewed to reduce excess capacity and gain efficiencies."
* **risks_removed**: "We may not be able to achieve maximum utilization of our manufacturing capacity."
* **risks_removed**: "Schneider, our Chief Executive Officer, plans to retire effective October 31, [YEAR]."

### rl-014: Right

Existential 0, risks removed 0, pricing -1, capacity/demand +0, tone +0, boilerplate only: no.

* **pricing_power_shift**: "The decrease of $35.8 million was due to lower coal sales price realizations offset in part by increased sales volumes"

### rl-129: Right

Existential 0, risks removed 2, pricing +1, capacity/demand +0, tone +0, boilerplate only: no.

* **pricing_power_shift**: "The increase in billed revenue per hundredweight achieved in [YEAR] reflects pricing initiatives we implemented during the year as part of our continued focus on yield improvement."
* **risks_removed**: "We may not achieve some or all of the expected financial and operating benefits of our corporate restructuring and the restructuring may adversely affect our business, results of operations, financial condition, and cash flows."
* **risks_removed**: "If we default under the terms of our Amended and Restated Credit Agreement or our accounts receivable securitization program and fail to obtain appropriate amendments to or waivers under the applicable financing arrangement, our borrowings under such facilities could be immediately declared due and payable."

### rl-054: Right

Existential 0, risks removed 0, pricing +1, capacity/demand +1, tone +1, boilerplate only: no.

* **pricing_power_shift**: "The remaining increase in revenue is primarily due to a 4% increase in average net sales prices and a 2% increase sales volume."
* **capacity_or_demand_inflection**: "We are planning to restart our Bernalillo plant during fiscal [YEAR], and anticipate running this plant as necessary to meet customer demand."
* **guidance_or_tone_shift**: "We expect to continue to benefit from an expanding U.S. economic cycle, as it relates to our businesses."

### rl-009: Wrong

Existential 1, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.

* **new_existential_risks**: "In the event that any of these lending institutions limit or discontinue dealer financing, we could experience a material adverse effect on our results of operations."

### rl-022: Right

Existential 0, risks removed 0, pricing -1, capacity/demand +0, tone -1, boilerplate only: no.

* **pricing_power_shift**: "Selling prices reached multi-year lows in [YEAR] ."
* **pricing_power_shift**: "Should imports of nitrogen fertilizer products into the United States continue, and not take this additional capacity into account, we could see a decline in pricing or potentially experience lower prices than those we saw in the spring and summer of [YEAR] ."
* **guidance_or_tone_shift**: "Should imports of nitrogen fertilizer products into the United States continue, and not fully take this additional capacity into account, we could see a decline in pricing or potentially experience lower prices than those we saw in the spring and summer of [YEAR]."

### rl-111: Right

Existential 0, risks removed 0, pricing -1, capacity/demand -1, tone -1, boilerplate only: no.

* **pricing_power_shift**: "Sales decreased 0.3%, workday adjusted, to $5.4 billion, driven by reduced sales in JanSan, industrial supplies, office furniture and technology products"
* **capacity_or_demand_inflection**: "This included workforce reductions and facility consolidations with an unfavorable impact of $18.6 million for the year ended December 31, [YEAR]."
* **guidance_or_tone_shift**: "with [YEAR] net sales expected to be flat to down 4% compared to [YEAR]"

### rl-107: Right

Existential 0, risks removed 2, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.

* **risks_removed**: "The latest extension to the Cooperative Agreement has expired and the DOE funding has been suspended."
* **risks_removed**: "Regulations related to “conflict minerals” may force us to incur additional expenses, may make our supply chain more complex and may result in damage to our reputation with customers."

### rl-017: Right

Existential 0, risks removed 0, pricing -1, capacity/demand -1, tone -1, boilerplate only: no.

* **pricing_power_shift**: "Advertising revenues have been, and are expected to continue to be, adversely impacted by the recent economic downturn resulting from the COVID-19 pandemic and reduced spending by advertisers"
* **capacity_or_demand_inflection**: "Operational changes and cost containment measures such as workforce reductions and the shift to digital-only editions for certain local Australian newspapers have caused, and may continue to cause, the Company to incur restructuring and other costs"
* **guidance_or_tone_shift**: "this growth may not be sustainable, particularly in the event of a prolonged economic downturn"

### rl-061: Right

Existential 0, risks removed 0, pricing +0, capacity/demand -1, tone +0, boilerplate only: no.

* **capacity_or_demand_inflection**: "We implemented a restructuring plan in the third quarter of fiscal year [YEAR] consisting of workforce reductions principally intended to focus resources on higher growth product lines"

### rl-023: Partly

Existential 0, risks removed 1, pricing -1, capacity/demand -1, tone +0, boilerplate only: no.

* **risks_removed**: "The California Franchise Tax Board examined our [YEAR] – [YEAR] California combined tax returns and challenged the "Method of Filing" of [COMPANY], Inc."
* **pricing_power_shift**: "While the availability of vehicle pricing information to consumers, increased competition for sales between similar branded dealerships and higher overall inventory levels have resulted in downward pressure on new vehicle pricing"
* **capacity_or_demand_inflection**: "We disposed of three dealership franchises and closed two stand-alone pre-owned vehicle stores during [YEAR]"

## F2. Stage 3 (tightened definitions)

### r3-02144: Wrong (foreign antitrust inquiry counted as existential)

Existential 1, risks removed 3, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.

* **new_existential_risks**: "the KFTC informed us that it is conducting an investigation into the public tender bidding activities of a number of life science instrument companies operating in Korea, including [COMPANY] Korea."
* **risks_removed**: "The number of suppliers who provide conflict-free minerals may be limited."
* **risks_removed**: "There are, for example, laws in several jurisdictions restricting research in genetic engineering, which can operate to narrow our markets."
* **risks_removed**: "Additionally, if ethical and other concerns surrounding the use of genetic information, gene therapy or genetically modified organisms become widespread, we may have less demand for our products."

### r3-03566: Partly (all boilerplate; nothing to check)

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### r3-05814: Right

Existential 0, risks removed 3, pricing +0, capacity/demand -1, tone +0, boilerplate only: no.

* **capacity_or_demand_inflection**: "We plan to exit a leased seating manufacturing facility in Martinsville, Virginia in the second half of fiscal year [YEAR]"
* **capacity_or_demand_inflection**: "Our overall manufacturing facility footprint is being reviewed to reduce excess capacity and gain efficiencies."
* **risks_removed**: "We may not be able to achieve maximum utilization of our manufacturing capacity."
* **risks_removed**: "Schneider, our Chief Executive Officer, plans to retire effective October 31, [YEAR]."
* **risks_removed**: "If the distribution or certain internal transactions undertaken relating to the spin-off do not qualify as tax-free transactions, the Company, our shareowners as of the Distribution Date, and [COMPANY] Electronics could be subject to substantial tax liabilities."

### r3-06218: Wrong (new credit facility as existential; 40% backlog drop marked +1)

Existential 1, risks removed 3, pricing +0, capacity/demand +1, tone +1, boilerplate only: no.

* **new_existential_risks**: "In connection with the planned acquisition, the Company has obtained financing commitments for a 5 year, $750 million asset-based credit facility and a 7 year, $2.3 billion term loan."
* **risks_removed**: "The terms of our credit agreement could adversely affect our operating flexibility."
* **risks_removed**: "Port, production or other delays could cause shortages of certain RV components or sub-components."
* **risks_removed**: "Construction, re-configuration, relocation or expansion of production facilities may incur unanticipated costs or delays that could adversely affect operating results."
* **capacity_or_demand_inflection**: "[COMPANY]’s total RV backlog as of July 31, [YEAR] decreased $930,742 or 39.9% to $1,401,057 from $2,331,799 as of July 31, [YEAR], with the decrease mainly attributable to our capacity expansions since the prior year allowing for increased production and therefore quicker delivery of units to dealers"
* **guidance_or_tone_shift**: "The reduction in the statutory U.S. federal income tax rate is expected to positively impact the Company’s future U.S. after-tax earnings."

### r3-03762: Partly (tone quote is not cautious)

Existential 0, risks removed 2, pricing -1, capacity/demand -1, tone -1, boilerplate only: no.

* **pricing_power_shift**: "While the availability of vehicle pricing information to consumers, increased competition for sales between similar branded dealerships and higher overall inventory levels have resulted in downward pressure on new vehicle pricing"
* **capacity_or_demand_inflection**: "We do not expect this replacement vehicle demand in the Houston market to continue into [YEAR]."
* **guidance_or_tone_shift**: "We do not anticipate significant declines in future periods."
* **risks_removed**: "The California Franchise Tax Board examined our [YEAR] – [YEAR] California combined tax returns and challenged the "Method of Filing" of [COMPANY], Inc."
* **risks_removed**: "For instance, negative publicity and legal proceedings related to events such as the well-known Volkswagen/Audi emissions issue may have a negative impact on the products we sell and the profitability of our dealerships related to those manufacturers could be adversely affected."

### r3-03705: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### r3-04585: Wrong (acquisition debt as existential)

Existential 1, risks removed 1, pricing +0, capacity/demand +0, tone -1, boilerplate only: no.

* **new_existential_risks**: "We will incur a substantial amount of indebtedness in connection with the financing of the Lexmark Acquisition."
* **risks_removed**: "That uncertainty was further increased by [COMPANY]'s recently announced a 15 percent targeted workforce reduction."
* **guidance_or_tone_shift**: "Tariffs or other restrictions on foreign imports could negatively impact our financial performance. The new U.S. administration has considered and announced potential tariffs on imports from Canada, Mexico and China as well as other jurisdictions."

### r3-06399: Right

Existential 0, risks removed 3, pricing +1, capacity/demand +0, tone +0, boilerplate only: no.

* **pricing_power_shift**: "gross margin as a percentage of net sales increased to 37.3% compared to 35.6% in the prior year primarily resulting from higher initial mark-ups, decreased markdown allowances, and reduced close-outs"
* **risks_removed**: "Risks Associated with Extending Credit to Customers."
* **risks_removed**: "Disruption of Information Technology Systems and Websites."
* **risks_removed**: "Manufacturers' Inability to Produce Our Goods in a Timely Manner or Meet Quality Standards ."

### r3-03814: Wrong (record backlog marked -1 for tone)

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone -1, boilerplate only: no.

* **guidance_or_tone_shift**: "Our record level of Oil and Gas segment backlog as of December 31, [YEAR] is reflective of the continued growth and market opportunities in long-haul project activity."

### r3-03701: Right

Existential 0, risks removed 3, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.

* **risks_removed**: "Growing demand for the development of cloud-based solutions may reduce demand for some of our existing hardware products."
* **risks_removed**: "Instability in economic conditions and government spending may adversely affect our business and reduce our operating results."
* **risks_removed**: "A strike or other interruption in service, including, among other things, widespread illness due to the COVID-19 pandemic and inclement weather experienced could adversely affect our ability to market or deliver products to customers on a timely basis."

### r3-04160: Right

Existential 0, risks removed 3, pricing +0, capacity/demand +0, tone +1, boilerplate only: no.

* **guidance_or_tone_shift**: "we are targeting a year-over-year growth rate for service revenue, excluding revenue from DXI, of approximately 25% in our fourth fiscal quarter"
* **risks_removed**: "Internet access providers and Internet backbone providers may be able to block, degrade or charge for access to or bandwidth use of certain of our products and services"
* **risks_removed**: "There is considerable uncertainty with respect to the state of law governing data transfers between the European Union ("EU"), and other countries with similar data protection laws, and the U.S."
* **risks_removed**: "Our infringement of a third party's proprietary technology could disrupt our business."

### r3-04811: Partly (capacity +1 on weak evidence)

Existential 0, risks removed 2, pricing +0, capacity/demand +1, tone +0, boilerplate only: no.

* **risks_removed**: "International sales may decrease if coverage and adequate levels of reimbursement from governmental and third-party payors outside of the United States are not obtained and maintained"
* **risks_removed**: "We also rely on a third party to handle our warehousing and logistics functions for European and Middle Eastern markets on our behalf."
* **capacity_or_demand_inflection**: "We are maintaining manufacturing and fulfillment operations to continue providing products to our customers."
* **capacity_or_demand_inflection**: "Throughout the United States market, cardiac surgery volumes recovered and product adoption continued."

### r3-01555: Partly (tone quote is a risk, not guidance)

Existential 0, risks removed 0, pricing +0, capacity/demand -1, tone -1, boilerplate only: no.

* **capacity_or_demand_inflection**: "The decrease in inventory was a planned measure to return inventory stock to adequate levels to meet demand needs."
* **capacity_or_demand_inflection**: "Revenue of $42.6 million during the fiscal year ended November 30, [YEAR] was $5.4 million lower than prior year revenue of $48.0 mainly due to a decrease in international sales of $6.7 million."
* **guidance_or_tone_shift**: "Restrictions imposed by advertising and social media platforms that we use may result in decreased sales and market presence."

### r3-01512: Right

Existential 0, risks removed 2, pricing +0, capacity/demand +0, tone +0, boilerplate only: no.

* **risks_removed**: "Developers and HVAC suppliers have reported longer lead times for furnaces and other HVAC equipment, which may affect the timing of placing new meters into service particularly those converting to natural gas."
* **risks_removed**: "We have not experienced material disruptions in our supply chain for goods and services to date."

### r3-06585: Right

Existential 0, risks removed 0, pricing -1, capacity/demand -1, tone -1, boilerplate only: no.

* **pricing_power_shift**: "More aggressive promotions, discounts, rebates, and the extension of payment terms offered by our competitors"
* **capacity_or_demand_inflection**: "These decreases are attributable to decreased consumer demand for firearms from the unprecedented levels of the surge that began in [YEAR] and remained for most of [YEAR]."
* **guidance_or_tone_shift**: "However, our credit evaluations of distributors and credit insurance may not be completely effective, especially if interest rate increases continue to exact an additional financial strain."

### r3-04193: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### r3-03897: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### r3-05159: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.


### r3-05029: Right

Existential 0, risks removed 4, pricing +0, capacity/demand +0, tone +1, boilerplate only: no.

* **risks_removed**: "The United Kingdom’s possible departure from the European Union could adversely affect us."
* **risks_removed**: "We may not be able to achieve cost savings as a result of any current or future restructuring efforts."
* **risks_removed**: "We have limited recent history of operating as an independent company, and our historical financial information is not necessarily representative of the results that we would have achieved as a separate, publicly traded company"
* **risks_removed**: "In connection with our separation from our former parent, our former parent agreed to indemnify us for certain liabilities and we agreed to indemnify our former parent for certain liabilities."
* **guidance_or_tone_shift**: "the long term outlook for category volume will be flat to slightly positive, there is no assurance this trend will continue"

### r3-06496: Right

Existential 0, risks removed 0, pricing +0, capacity/demand +0, tone +0, boilerplate only: yes.

