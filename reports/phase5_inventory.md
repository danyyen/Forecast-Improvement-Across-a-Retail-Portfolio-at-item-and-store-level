# Phase 5: How much stock to hold, where it will run out, and what changes the answer

## Read this first

**The question.** The forecast says how many units will sell. How much extra should be held in case it is wrong or a delivery is late, where will shelves still run out, and what happens if demand jumps or a lead time lengthens?

**Who it is for.** Supply planners, demand planners and leaders who decide how much stock to carry. No inventory theory is needed. A step by step guide with every chart explained is in `docs/plain_guide_phases_5_to_7.md`.

**What to read before it.** `reports/phase3_forecasting.md` for the forecast and its ranges, and `reports/phase4_promotions.md` for the promotion findings. Technical words are explained in `docs/glossary.md`.

**What it hands to the next phase.** A stock plan by item and week, a stockout risk list, safety stock figures and seven scenarios. Phase 6 sizes five options for leadership from them.

**The idea in one paragraph.** A shopkeeper expects to sell 100 tins a week, and the order takes two weeks to arrive. Stock for 200 tins covers the forecast. A busy week of 140 empties the shelf before the delivery lands. The tins held for that week are the *safety stock*. This phase works out how many to hold for each of 3,859 items.

**Four words used throughout.** *Lead time* is the weeks between placing an order and having the stock. *Service target* is the chance of getting through a replenishment window without running out, so 95% means 19 windows in 20. *Fill rate* is the share of demanded units that were available. *Weeks of cover* is stock divided by a week of average demand.

A 95% service target takes about 1.2 weeks of safety stock and fills 98% of units on forecast dates the rule had not seen. Reaching 99% takes 2.1 times that stock. Promoted weeks need about three times the buffer of normal weeks on variable items. Over the next 12 weeks, simulated late deliveries cause nearly half of the lost sales, and a lead time two weeks longer that nobody plans for loses 32% of demand. A promotion calendar that reaches past the lead time cuts the stock needed by 10% to 25%.

The forecast from Phase 3 becomes stock here. The unit is the account's stock of an item, which is the view of a manufacturer that ships to one key account. Because the data holds no prices, stock is measured in units and in weeks of cover. A week of cover is a week of average demand. The *replenishment window* used below is the lead time plus the one week between orders, the stretch of demand the stock has to cover.

Two kinds of input sit under the results, and the difference matters when reading them.

* **Real.** Demand and forecast error come from the Phase 3 backtest of every item, 8 past forecast dates, 12 weeks ahead, stores added up to item level.
* **Simulated.** The data holds no lead times, supplier delivery records or stock on hand. Those are simulated, every simulated column starts with `sim_`, and every assumption is listed in `outputs/inventory/sim_assumptions.csv`. A planning team replaces them with real figures by editing that table.

Reproduce it with `python -m src.safety_stock`, `calendar_value` and `inventory_sim`. The walkthrough is `walkthroughs/11_inventory.py`, and every choice is in `docs/decision_log.md`, entries D40 to D44.

## What each business question rests on

| Question | Answer in one line | Visual proof |
|---|---|---|
| How much safety stock should we carry? | 1.2 weeks of cover for a 95% target, and 2.1 times that for 99% | Findings 1 to 3: `p5_01` to `p5_04` |
| Where will we run out of stock? | Mostly variable and lumpy items, in Grocery I and beverages, from week 3 | Finding 4: `p5_05` to `p5_09` |
| What if demand rises 20% or lead times lengthen? | Unplanned, a lead time 2 weeks longer loses 32% of demand | Finding 5: `p5_10`, `p5_11` |
| What is a longer promotion calendar worth? (from Phase 4) | 10% to 25% less safety stock | Finding 6: `p5_12` |

## Six findings

**1. A 99% service target takes 2.1 times the safety stock of 95%.**
Safety stock is the buffer held on top of the forecast. The more of it, the less often an item runs out, with sharply diminishing returns.

*Example.* An item sells 100 units a week. A buffer of 1.2 weeks of cover means holding 120 extra units on top of the forecast. A 95% service target means that in 19 replenishment windows out of 20 those units are enough.

Each point below was scored on forecast dates the rule had not seen. The rule for each of the 8 past dates was learned on the other 7, the way a student is marked on questions that were not in the revision pack.

![Service against stock](figures/p5_01_service_vs_stock.png)

A 90% target takes 0.7 weeks of stock and fills 97.0% of units. A 95% target takes 1.2 weeks and fills 98.3%. A 98% target takes 1.9 weeks and fills 99.2%, and 99% takes 2.5 weeks for 99.5%. Going from 95% to 99% more than doubles the stock to lift the share of units filled by 1.2 points. Achieved service tracked the target closely (94.5% for a 95% target, 98.9% for 99%), so the curve can be trusted.

I recommend one target for every item, set at 95%. The usual alternative is class targets of 98% for A items, 95% for B and 90% for C. On this range they use 1.63 weeks of stock and fill 98.9% of units, which a flat 97% matches with 1.59 weeks. Without prices every unit of stock is worth the same, and equal service for every item then covers the most units for a given stock. Class targets earn their place once items differ in value, and a planning team with prices can test that.

**2. Promoted weeks need about three times the safety stock on variable items.**
The buffer is read from how far demand strayed from the forecast over a replenishment window, which is the lead time plus the weekly review. A window with a known promotion strays much further.

*Example.* A forecast of 100 units in a quiet window might be missed by 26. In a window with a promotion the same forecast of 100 can be missed by 175, so the buffer has to be larger to give the same protection.

![Promoted weeks need more stock](figures/p5_02_promotion_needs_more_stock.png)

For a 3 week window and a 95% target, steady items need extra stock of 26% of the forecast in normal weeks and 37% when a promotion is known. Variable items need 56% and 175%. Lumpy items need 54% and 184%.

**3. Allowing for known promotions brings service back toward target.**
The *allowance* is simply a bigger buffer in windows where a promotion is known. Without it the buffer is sized for a quiet week, and a promoted week eats it.

Without the allowance, promoted windows fall 1 to 4 points short of a 95% target. With it they land within about 2 points.

![Service in promoted windows](figures/p5_03_service_in_promoted_windows.png)

For A items, service in promoted windows rises from 90.8% to 93.1% and the share of units filled from 96.3% to 97.6%. For B and C items the allowance lifts service from 93.6% and 93.2% to 95.5% and 95.4%. The allowance moves stock to where it is needed: A items hold 1.30 weeks of safety stock in promoted windows against 0.95 without it, and 0.89 weeks in normal windows against 1.17.

Phase 4 asked whether the Phase 3 planning range holds in promoted weeks. The answer depends on whether the plan is known.

![Range misses in promoted weeks](figures/p5_04_range_misses_promoted_weeks.png)

In weeks 1 and 2, where the promotion is known, the range holds 83% of the time in promoted weeks and 83% in normal weeks. In weeks 3 to 12, where no promotion is known, it holds 75% in promoted weeks against 80% in normal weeks, and 19% of promoted item weeks sell above the top of the range, against 5% of normal weeks. The range misses on the high side, which is the side that empties shelves.

**4. Over the next 12 weeks, stockouts build from week 3, and variable items lose the most.**
The 12 weeks from 14 August 2017 were played forward 500 times for each of 3,859 items under a weekly *order up to policy*, which each week orders enough to bring stock plus orders on the way back up to a target. Demand in each play is the forecast plus a real run of past forecast errors, so the lean and the way errors repeat from week to week carry over. Think of rolling the next 12 weeks 500 times, each time with different luck in demand and in delivery, and counting how often each item ran out. Lead times, late deliveries and starting stock are simulated.

Over all items the base case fills 92.4% of demand, which is 7.6% lost. The loss has three sources, added one at a time.

![Where lost sales come from](figures/p5_05_where_lost_sales_come_from.png)

Demand error alone, with every item starting at its target stock and no late delivery, loses 4.0%. That is the 95% design, as it should be. A simulated starting stock adds almost nothing (4.1%). Simulated late deliveries take the loss to 7.6%, so they cause 46% of it. The result depends on the late delivery rates assumed (20% of ambient orders a week or two late), which is why real delivery records are the first thing to ask for.

![Stockout risk by week](figures/p5_06_stockout_risk_by_week.png)

The share of items short in a week is under 1% in week 1, 4% in week 2 and 12% in week 3, then sits between 13% and 15%. The early weeks lean on the simulated stock already on hand and on the way.

![Lost units by category](figures/p5_07_lost_units_by_category.png)

Grocery I (1.6 million units) and beverages (1.3 million) hold 56% of the lost units. Lost units run at 8% to 9% of demand in both. Shelves follow variability more than category: steady items lose 6.1% of demand, variable items 14.6% and lumpy items 19.6%.

![Items most at risk](figures/p5_08_items_most_at_risk.png)

The 12 items with the most expected lost units are all A items, 8 of them variable or lumpy and half of them beverages. 6 of the 12 are already on the Phase 4 planner queue. The two largest, items 2042947 and 2013931, are not. Both are planner owned beverages with a balanced lean and almost no promotion, so the queue gave them 23 and 0 units of exposure against a cut of 1,848. The stockout list in `outputs/inventory/stockout_risk_by_item.csv` should sit beside the queue in the weekly demand review. Of the 50 items with the most lost units, 20 are on the queue.

![One promoted item](figures/p5_09_one_item_projection.png)

One promoted produce item, 1503844, shows what a single item looks like. In the typical future it holds about 26,000 units at the end of each week against weekly demand of about 42,000. From week 3 the chance of running out in any one week is 13% to 16%, about one future in seven, and 69% of the futures see at least one stockout over the 12 weeks.

**5. A longer lead time that nobody plans for is the costliest change.**
Seven scenarios were run on the same 500 futures, so a difference between scenarios comes only from the scenario. "Planned for" means the order policy knows about the change and sets its target and safety stock for it.

*Example.* An order of tuna takes two weeks to arrive. The supplier now takes three. If nobody tells the ordering system it keeps ordering as if the stock lands after two weeks, and the shelf is empty in the third week. If it is told, it orders one week earlier and holds more.

![Scenarios](figures/p5_10_scenarios_lost_sales.png)

Demand 20% higher than forecast loses 13.6% if nobody notices and 9.2% if planners raise the forecast after 2 weeks. A lead time one week longer loses 19.3% if the policy is not told and 7.6% (the base case) if it is. Two weeks longer loses 31.7% unplanned and 12.0% planned. The lesson is that a changed lead time has to reach the order policy at once.

![The cost of planning for longer lead times](figures/p5_11_cost_of_longer_lead_times.png)

Protection has a price. Planning for a lead time one week longer lifts safety stock from 6.3 million units to 9.2 million and holds the fill rate at 92.4%. Two weeks longer needs 12.1 million units, 1.9 times the base, and the fill rate still falls to 88.0%, so in this simulation safety stock does not fully offset a much longer lead time.

**6. A promotion calendar that reaches past the lead time cuts the stock needed by 10% to 25%.**
Phase 4 retrained the champion with the promotion plan known 4, 8 and 12 weeks ahead. Here each retrained forecast is turned into the safety stock needed for the same 95% service, using real demand on the 650 item sample.

![A longer calendar saves stock](figures/p5_12_calendar_saves_stock.png)

For items with a 2 week lead time (a 3 week window) a calendar known 4 weeks ahead cuts safety stock by 10%, and a longer one adds nothing. For items with a 4 week lead time (a 5 week window) the saving is 18% at 4 weeks, 23% at 8 weeks and 25% at 12 weeks. For a 2 week window the saving is zero, because a 2 week plan already covers it. The calendar has to reach at least as far as the replenishment window, and an 8 week calendar gets about 90% of the full saving for items with the longest lead times. Promoted windows need 19% to 38% less stock, while normal windows need 4% to 13% more, because once promoted weeks are forecast properly normal weeks lose the cushion the old lean gave them. The numbers above are net of both. They are an upper bound, because the backtest promotions ran exactly as agreed.

## One more check: orders in whole lots

The simulation lets an order be any size. A real order often has a minimum quantity, or must be a whole number of cases or pallets. The data holds no pack sizes, so a lot is set here as a number of weeks of the item's average forecast, and every order is rounded up to a whole number of lots. *Example.* An item sells 100 a week and the policy wants 130. With a lot of one week (100 units) it orders 200.

![Whole lot ordering trades fewer orders for more stock](figures/p5_13_order_lots.png)

The same safety stock, the same 500 futures and the same late deliveries are used in every run (`outputs/inventory/order_lot_test.csv`).

| Lot | Orders per item in 12 weeks | Average stock, weeks of cover | Demand filled |
|---|---|---|---|
| Any size | 11.8 | 1.1 | 92.4% |
| Half a week | 11.5 | 1.27 | 93.8% |
| One week | 10.5 | 1.45 | 94.6% |
| Two weeks | 6.3 | 1.86 | 95.3% |
| Four weeks | 3.5 | 2.70 | 96.2% |

Bigger lots mean fewer orders and more stock. The fill rate rises only because more stock is held. A one week lot lifts the fill rate to 94.6% at 1.45 weeks of cover, close to what a 98% service target gives (95.2% at 1.60 weeks, Phase 6). Lots therefore act like extra safety stock, and the safety stock figures in this report are a floor for items ordered in cases. The base case is unchanged, because it uses any size. The orders also bunch: the busiest week of orders is 12% above the recent run rate with half week lots, 37% with one week lots and 97% with two week lots, partly because every item starts from the same date in the simulation.

## Questions for the business

* What are the real lead times and delivery records by supplier? Simulated late deliveries explain 46% of the lost sales, so real on time in full figures would change the answer more than anything else.
* Is there stock data at the account's warehouse and stores? It would replace the simulated starting stock, and settle the stocking question left open in Phase 4 about slower shelves.
* What case fill rate does the account expect? A 95% target fills 98.3% of units, and the account may want more or be content with less.
* How far ahead can the promotion calendar be locked? An 8 week calendar captures about 90% of the saving for long lead items.
* Are prices or margins available? They would turn units into investment and let class targets be tested against one flat target.

## Limits

* Lead times, late deliveries and starting stock are simulated. The level of every simulated result (the 92.4% fill rate, the 7.6% lost) depends on them. Comparisons between scenarios and between items use the same simulated inputs and hold more firmly than the levels.
* The account's stock is treated as one pool per item, the warehouse and stores together. Store level shortages are not modelled.
* Demand that stock cannot meet is lost and never recovered, as in a grocery aisle.
* Demand uncertainty comes from 8 past forecast dates that hold one Christmas. The buffer for a window of a given length is read from all windows of that length pooled together, and service is judged by holding one date out at a time and checking the rule against it.
* The service curve counts a shortage against the whole replenishment window, so a surplus late in the window offsets a shortage early in it. For example, running out in week 1 and having 20 spare units in week 3 counts as no shortage. That is the usual planner's approximation, and it gives a higher fill rate (98.3%) than the week by week simulation at the same design (96.0%).
* The calendar saving comes from a 650 item replay, which means the saving was measured on 650 items and not on all 3,859. For a 2 week window the measured saving moves between 0% and 5% from noise alone, which sets the floor on what to believe.
* No prices, costs or holding costs are assumed anywhere. Investment is in units and weeks of cover.
* Orders can be any size in the base case. The whole lot check above shows what changes when they cannot, using lot sizes set in weeks of forecast because the data holds no pack sizes.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| The forecast and its past misses from Phase 3 | Safety stock factors (`outputs/inventory/safety_factors.csv`) | Phase 6 sizes the service target options from them |
| The promotion findings and the calendar what if from Phase 4 | A stock plan by item and week (`outputs/inventory/shipment_plan_next12.csv`) | Phase 7 loads it into Power BI |
| Simulated lead times, late deliveries and starting stock | A stockout risk list (`outputs/inventory/stockout_risk_by_item.csv`) | Phase 6 puts its top 50 beside the Phase 4 queue |
| | Seven scenarios (`outputs/inventory/scenario_summary.csv`) | Phase 6 builds the delivery, lead time and reaction speed asks from them |

## What goes to the next phases

* **Phase 6, S&OP.** The decisions leadership can weigh now have numbers: the service target (1.2 weeks of cover for 95%, 2.1 times that for 99%), the cost of protecting against longer lead times (1.9 times the safety stock for two weeks), the share of lost sales tied to late deliveries (46% in the simulation), and the value of a longer promotion calendar (10% to 25% of safety stock).
* **Phase 7, Power BI.** The data model tables are `shipment_plan_next12.csv` (forecast, planned shipment, expected stock and chance of stockout by item and week), `stockout_risk_by_item.csv`, `scenario_summary.csv` and `service_curve.csv`, all in `outputs/inventory/`.
* **The demand review.** The stockout risk list sits beside the Phase 4 planner queue, since the two overlap on only 6 of the 12 largest risks.
