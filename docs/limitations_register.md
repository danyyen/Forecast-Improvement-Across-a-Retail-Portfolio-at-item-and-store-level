# Limitations register

Every limit in this project in one table. For each one it says what it touches, how much it could move the results, and which real record would remove it. Use it to answer the question a careful reviewer asks: "what would you do with real data?"

Where a limit could be tested with the data in hand, the project tested it, and the result is in the third column. Where it could not, the column says so. Terms are in `docs/glossary.md`.

**How to read the size column.** Large means the headline result could change. Medium means a level or a ranking inside one ask could change. Small means the effect is local and the recommendation stands.

| # | Limitation | What it touches | What the tests show | Size | What would remove it | Who holds it |
|---|---|---|---|---|---|---|
| 1 | Lead times are simulated: 1 week for fresh, 2 for shelf stable, 4 for non food | Safety stock, stockouts, every Phase 5 and 6 level | Moving every lead time one week shorter or longer changed the share of demand lost at a 95% target from 7.6% to 9.1% and 7.6%, and the safety stock from 6.3 million units to 4.2 million and 9.2 million. A 99% target still cost more stock per unit won back at every step (1.1 to 3.5 units of stock held on average per unit won back) | Medium | Lead times by supplier and range | Supply planning |
| 2 | Late deliveries are simulated: 10%, 20% and 30% of orders by range | The finding that late deliveries cause 46% of lost sales, and Ask 2 | With half as many late deliveries the share is 31%. With 1.5 times as many it is 55%, and with twice as many 61%. Lost sales at a 95% target ranged from 6.0% to 10.5% | Large | Supplier on time in full records | Logistics |
| 3 | Starting stock is simulated: 0.5 to 2 weeks of cover | The first weeks of the plan and the level of lost sales | Half the starting stock lifts the loss at 95% to 10.7%, and 50% more lowers it to 7.0%. The ranking of the options did not change | Medium | Stock on hand at the account's warehouse and stores | Account and logistics |
| 4 | No prices, margins or holding costs | Every money question | Not testable without a price. The break even ratios in `outputs/sop/break_even_ratios.csv` state each trade off as a ratio of stock held on average to sales won back, so finance can start from them, but they are not profit thresholds until margin and holding cost exist. The calendar saving still counts the safety stock target, which is above the stock held on average | Large | Margin per unit and holding cost per unit | Finance |
| 5 | No supply capacity | The reaction speed ask, the supply requirement | A quick reaction asks for 1.3 to 2.4 times the recent run rate in one week across the sensitivity settings. Whether supply can deliver that is open | Large | Weekly capacity and how far it can flex | Supply planning |
| 6 | Planner override hit rates are simulated | Ask 4, the break even hit rates | Not testable. The adjustment log is built and empty | Medium | A log of real overrides with reasons | Demand planning |
| 7 | The calendar gains are upper bounds, because backtest promotions ran exactly as agreed | Ask 3, the stock saved and the lean removed | Not tested. A calendar that changes after the lock gives back part of the gain | Medium | A record of how often promotions change after they are agreed | Sales and key account |
| 8 | One Christmas in the history. The ranges, the champion choice and the safety stock rule were first validated with some look ahead, because a date could use outcomes of dates that finished later | Forecasts that reach December, the accuracy comparison, range coverage, the safety stock test | Repeated strictly in time (`python -m src.strict_validation`, `outputs/validation/strict_checks.csv`), so that each tested date uses only outcomes already known on it: range coverage on the last 3 dates, with the champion also chosen from known outcomes, is 82.0% at store level and 81.6% at item level, against 82.2% and 82.5% before. A champion chosen from known outcomes only picks TSB for occasional and lumpy series, and scores 31.6% error on the last 3 dates against 31.5%, with the benchmark at 34.9%. Safety stock at a 95% target learned from earlier dates only fills 99.1% of units against 99.0%, with 10% more stock (32.1 million against 29.2 million units); only the 95% target was repeated. The test windows come from the safety stock backtest, which has no simulated deliveries, so the levels differ from the 92.4% in the simulation | Small | More history, so a choice can be made on early dates and scored on later ones | Demand planning |
| 9 | The champion model does not beat simple methods on slow sellers when each series counts equally | Forecasts for occasional and lumpy series | On scaled error the machine learning champion scores 3.03 on occasional series against 2.48 for TSB, and 2.69 on lumpy series against 2.35 for TSB and Croston. These series are 13% of series and about 3% of units | Small | A change of method for those series, followed by a new backtest | Demand planning |
| 10 | Stock is one pool per item, so store shortages are not modelled | Stockout risk by item | Not tested | Medium | Store level stock | Account and logistics |
| 11 | Orders can be any size, unless a lot is set | Order frequency, stock held | Ordering in whole lots of one week of average forecast lifts average stock cover from 1.1 to 1.45 weeks and the fill rate from 92.4% to 94.6%, and cuts orders per item from 11.8 to 10.5. Lots act like extra safety stock | Medium | Pack sizes and minimum orders from the supplier master data | Supply planning |
| 12 | Item errors in the simulation are drawn independently, so a shock that hits every item together is not in the base case | Totals across items move less than they would in a real shock | The demand 20% higher scenarios stand in for such shocks | Medium | A model of shared shocks, built from real shock records | Demand planning |
| 13 | Promotion lift on slower shelves includes stocking effects, and produce, deli and a few small categories have no clean read | Phase 4 lift tables for those groups | Not testable without stock levels | Small | Stock availability flags | Account |
| 14 | History before June 2015 holds feed gaps with an unknown cause | What history the models can learn from | Not tested. The clean window starts in June 2015 | Small | An explanation from the data owner | Data owner |
| 15 | One public data set from one chain in Ecuador, 2013 to 2017 | Whether the levels carry to another account | Not testable. The method carries. The levels do not | Large for reuse, small for method | Apply the same steps to your own account | Whoever reuses it |

## What the first rows say together

Rows 1 to 3 are the simulated supply inputs. The tests in `outputs/sop/sensitivity_summary.csv` moved each of them in turn across eight settings. In every setting:

* a 99% service target cost more stock per unit of sales won back than a 97% target did, and a 97% target cost more than 95% (so the order of the service steps held)
* a 99% target lowered lost sales and an unnoticed 20% demand rise lost more sales than a quick reaction (so the direction of Asks 1 and 5 held)
* the planner queue covered 11% to 12% of expected lost units, and the queue plus the top 50 stockout items covered 20% to 22% (so Ask 4 held)
* each week of delay in noticing a 20% rise cost between 0.4 and 0.6 points of demand

What moved was the level. The loss at a 95% target ran from 6.0% to 10.7%, and the share caused by late deliveries from 31% to 61%. So the order of the recommendations is sturdy and the size of each benefit depends on real records, mainly rows 1 and 2.

## Priority order for real data

1. Supplier delivery records and lead times (rows 1 and 2). They move the results most.
2. Margin and holding cost (row 4). They turn the break even ratios into decisions.
3. Weekly supply capacity (row 5). It turns requirements into shortages.
4. Stock on hand (rows 3 and 10).
5. Override log, calendar change record and pack sizes (rows 6, 7 and 11).
