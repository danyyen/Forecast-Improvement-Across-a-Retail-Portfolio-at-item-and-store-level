# Phase 6: S&OP decision memo for the cycle starting 14 August 2017

Five approvals are needed this cycle. Keep the service target at 95% for every item, because 99% holds 2.1 times the safety stock to win back 4 points of sales. Put delivery reliability and lead time changes on a standing footing, which is worth about 2 million units of safety stock in the simulation. Lock the promotion calendar 8 weeks ahead for promoted items. Give planners one weekly list of 130 items. Check demand every week, because each week of delay in noticing a 20% rise costs half a point of sales. In the simulation the package orders about 5% less than the last 12 weeks on average, since the plan itself sits 4% under recent sales, and its busiest week needs 8% headroom over the recent run rate.

The memo answers the last of the eight business questions: what should leadership approve this S&OP cycle, and what does each choice cost. The framework it sits in, with roles, inputs, triggers and the weekly check, is in `docs/sop_framework.md`.

## Read this first

**The question.** What should leadership approve this cycle, and what does each choice cost in units, in sales and in supply?

**Who it is for.** Senior leaders and the teams that act on the decisions: demand planning, supply planning, logistics, sales and finance. No technical background is needed. Each ask can be read on its own.

**What to read before it.** Nothing is required. For the reasoning behind the numbers, `reports/phase5_inventory.md` covers stock and `reports/phase4_promotions.md` covers promotions. Technical words are explained in `docs/glossary.md`.

**What S&OP is.** Sales and operations planning, a monthly cycle in which the demand plan and the supply plan are reconciled and leadership decides. The practice grew out of manufacturing companies in the 1980s. An *ask* in this memo is one decision put to leadership, with options, a recommendation and an owner.

**How the numbers were produced.** Each option was run on the same 500 simulated futures for 3,859 items, so any difference between options comes from the option. Demand and forecast errors are real. Lead times, late deliveries and starting stock are simulated.

**What it hands on.** The five asks go to the dashboard in Phase 7 and to the case study in Phase 8.

![Five asks for leadership](figures/p6_10_five_asks.png)

## What the numbers rest on

Two kinds of input sit under every figure, and the difference matters when reading them.

* **Real.** Demand, forecast errors, the promotion calendar and the promotion effect come from Phases 3 and 4: the champion forecast for the 12 weeks from 14 August 2017 and its backtest on 8 past forecast dates.
* **Simulated.** Lead times, late deliveries and starting stock are simulated, every column starts with `sim_`, and the assumptions are listed in `outputs/inventory/sim_assumptions.csv`. Levels such as the 7.6% lost depend on them. Comparisons between options use the same inputs and hold more firmly than the levels.

The data holds no prices, costs, production capacity or delivery records. Nothing in this memo assumes any of them. Trade offs are in units, in points of demand lost, and in weeks of supply. A week of supply is 5.86 million units, which is what the same shelves sold per week over the last 12 weeks. That average is called the *run rate*. It is a yardstick for how large an ask is. It is not a measure of what supply can deliver.

## Reconciling demand and supply

**The demand plan sits 4% under recent sales and peaks in weeks 8 and 12.**
The plan is the Phase 3 forecast: 67.6 million units over 12 weeks, 3.8% under the last 12 weeks of sales on the same shelves. Week 8 covers the first days of October and week 12 the first days of November, the pay cycle peak found in Phase 1, and they run 4.9% and 6.2% above the recent run rate. The other ten weeks sit 2% to 7% under it.

![Demand plan against recent sales](figures/p6_01_plan_against_recent_sales.png)

Phase 3 noted that the model follows the recent weeks that did not hold a month start, which were weaker than the 13 week average, and sits 5% under the simple benchmark. The demand review should confirm that a plan 4% under recent sales is intended. Backtest results say the model leans 3% low overall, so for items where a stockout hurts more than extra stock the upper part of the planning range is the safer reading.

By category the gap is not even. Cleaning (7.3% under) and home care (6.4% under) sit furthest below recent sales among the categories that hold at least 1% of units. Everything else of size sits 2% to 4% under.

![Plan against recent sales by category](figures/p6_02_plan_against_recent_sales_by_category.png)

A few small ranges point the other way. School and office supplies are planned 108% above the last 12 weeks, which fits the school season on the coast and in the highlands, and home and kitchen I and lingerie sit about 11% above. Together they carry well under 1% of units. The demand review should still read them, because a plan above recent sales is a supply request as well.

**What each ask needs from supply.**
The base plan in the simulation orders 65.5 million units over the 12 weeks, 6.8% under the recent run rate. The plan is lower and stock on hand covers part of the early weeks. Stock on hand is simulated, so the level should be read loosely. The busiest week of orders sits 6% above the run rate.

Each option below was run on the same 500 simulated futures with no cap on supply. The chart shows the extra units each option orders over 12 weeks, against the 95% base case, in weeks of current supply.

![What each ask needs from supply](figures/p6_03_what_each_ask_needs_from_supply.png)

A 99% target asks for 1.8 extra weeks of volume, 10.4 million units, and 7.2 million of them in the first four weeks. In other words, supply would have to ship the equivalent of nearly two additional weeks of normal sales over the 12 weeks. Halving late deliveries asks for 0.2 weeks. The data holds no capacity, so these are requirements. The question for supply is whether it can deliver them.

## Ask 1. Keep the service target at 95% for every item

![Service target trade off](figures/p6_04_service_target_trade_off.png)

| Target for every item | Safety stock target | Demand lost over 12 weeks | Extra safety stock target against 95% | Extra stock held on average over the 12 weeks | Sales won back | Average stock per unit won back |
|---|---|---|---|---|---|---|
| 90% | 4.0M | 10.2% | 2.3M less | 1.5M less | 1.8M lost | 0.8 |
| 95% | 6.3M | 7.6% | 0 | 0 | 0 | |
| 97% | 8.3M | 5.9% | 2.1M | 1.5M | 1.1M | 1.3 |
| 98% | 10.2M | 4.8% | 3.9M | 2.8M | 1.9M | 1.5 |
| 99% | 13.3M | 3.4% | 7.0M | 5.2M | 2.9M | 1.8 |
| 99.5% | 17.2M | 2.4% | 10.9M | 8.4M | 3.6M | 2.4 |

Every step up costs more stock per unit of sales won back. The last column reads like this: at 99%, holding 1.8 extra units of stock on average over the 12 weeks wins back one unit of sales that would otherwise be lost. The safety stock target is a level to order up to, and stock is drawn down and sold, so the stock actually held is lower than the rise in the target (5.2 million units on average against 7.0 million). Holding cost is charged on stock held, so the last column uses the average. Going from 95% to 99% takes the safety stock target from 6.3 million to 13.3 million units and recovers 4.2 points of demand. Stock stays on the shelf and keeps protecting after week 12, so the last column overstates the cost over a longer view, but the order of the steps holds.

A 95% target is the chance of covering demand in one replenishment window. It does not mean 5% of units are lost: in the safety stock backtest, which has no late deliveries and no random starting stock, a 95% target filled 98.3% of units. The simulation loses more, 7.6%, because it adds late deliveries and a random starting stock. With simulated late deliveries removed the same stock loses 4.1%, so delivery is the largest single reason. A higher target buys stock against a problem that Ask 2 addresses more directly.

Class targets of 98% for A items, 95% for B and 90% for C use the same stock as a flat 97% for the same share of units filled (Phase 5, D41). They earn their place once prices exist and items differ in value.

* **Recommendation:** keep 95% for every item and revisit when finance supplies margin and holding cost.
* **Owner:** demand planning lead, with finance for the price test.
* **What would change it:** prices showing that lost sales on a named range cost far more than the stock to protect them.

## Ask 2. Share delivery records, aim to halve late deliveries, and pass every lead time change to the order policy at once

![Delivery reliability in stock](figures/p6_05_delivery_reliability_in_stock.png)

| Option | Demand lost | Safety stock | Extra orders over 12 weeks |
|---|---|---|---|
| Late deliveries as simulated | 7.6% | 6.3M | 0 |
| Hold stock to match a halving | 6.0% | 8.3M | not run |
| Halve late deliveries | 6.0% | 6.3M | 1.0M |
| No late deliveries | 4.1% | 6.3M | 2.1M |

Halving late deliveries cuts the loss from 7.6% to 6.0%. Reaching the same 6.0% with stock takes 2.0 million units more safety stock, 32% more. Simulated late deliveries cause 46% of the lost sales, so the delivery assumptions carry more weight than any other simulated input, and real on time in full records by supplier would replace them.

A lead time that changes without reaching the order policy is the costliest event in the scenarios. When the policy is told, the stock follows.

| Lead time change | Demand lost, policy not told | Demand lost, policy told | Extra safety stock when told |
|---|---|---|---|
| 1 week longer | 19.3% | 7.6% | 2.9M |
| 2 weeks longer | 31.7% | 12.0% | 5.8M |

One caution comes from the simulation. When the order policy is told of a longer lead time it fills the longer pipeline in one go, which asks supply for 2.4 times the run rate in one week for a 1 week change and 3.8 times for a 2 week change. A real plan would spread the build over several weeks, and that spread was not tested.

* **Recommendation:** approve three things. A standing rule that any change to a lead time goes to the order policy the week it is known. A data request for delivery records and lead times by supplier. A target to halve late deliveries, set once the records show where they sit, starting with ambient items.
* **Owner:** supply planning lead and logistics.
* **What would change it:** records showing late deliveries well below the simulated 20% of ambient orders, in which case stock and not delivery sets the loss.

## Ask 3. Lock the promotion calendar 8 weeks ahead for promoted items, and 4 weeks at the least

![Calendar lock](figures/p6_06_calendar_lock.png)

| Calendar locked | Safety stock saved | Promoted weeks 3 to 12, forecast lean | Normal weeks 3 to 12, forecast lean | Accuracy gain, all weeks |
|---|---|---|---|---|
| 2 weeks (today) | 0 | 17% low | 7% high | 0 |
| 4 weeks | 0.53M | 15% low | 5% high | 0.2 points |
| 8 weeks | 0.55M | 10% low | 3% high | 0.4 points |
| 12 weeks | 0.52M | 5% low | 0% | 0.8 points |

A 4 week lock captures the stock saving, about 8.5% of the safety stock. It comes from ambient items, whose replenishment window is 3 weeks (0.50 million units), and from the non food ranges with 4 week lead times (0.04 million units). Perishable items have a 2 week window that today's calendar already covers. The differences between 0.53, 0.55 and 0.52 million units sit inside the noise of a 650 item replay.

The forecast lean keeps falling with a longer lock. Promoted weeks beyond week 2 hold 34% of the units and are forecast 17% low today. At 8 weeks the lean is 10%, and at 12 weeks it is 5%. Eight weeks takes the lean about 60% of the way down and asks the commercial team to settle promotions two months out, which is a smaller change than twelve.

Both panels are upper bounds. The backtest promotions ran exactly as agreed, and a calendar that changes after the lock gives back part of the gain. The data does not show how often promotions change after they are agreed.

* **Recommendation:** lock 8 weeks ahead for promoted items, and never less than 4 weeks.
* **Owner:** sales and key account, with demand planning.
* **What would change it:** evidence that promotions move often after a lock, in which case the shorter lock is what holds.

## Ask 4. Review the 100 item queue plus the top 50 stockout items, log every override, and set no blanket multipliers

![Planner time](figures/p6_07_planner_time.png)

| List a planner reviews | Items | Share of expected lost units covered |
|---|---|---|
| Phase 4 queue | 100 | 12% |
| Stockout list, top 50 | 50 | 15% |
| Queue plus top 50 stockout items | 130 | 21% |
| Queue plus top 100 stockout items | 171 | 27% |

The queue is ranked on promotion, forecast lean and lift checks, and the stockout list on expected lost units. They overlap on 20 of the top 50 stockout items. Adding the 30 stockout items the queue misses lifts coverage from 12% to 21%. A length of 130 items is a setting, and the real figure is what a planner can review in a week.

Overrides need evidence. Phase 4 found that a 10%, 20% and 30% override in promoted weeks 1 and 2 needs a hit rate of 60%, 73% and 87% to break even, and a rule that multiplied promoted weeks up by the observed lean lost 1.8 points when tested on later dates. Those hit rates are simulated, because no override record exists. The adjustment log in `docs/adjustment_log.md` starts the record.

* **Recommendation:** run the 130 item list weekly, log every change with a reason code, set no blanket multiplier, and review the log after 8 weeks against the break even hit rates.
* **Owner:** demand planning lead.
* **What would change it:** a log showing hit rates above break even for a type of override, which then earns a wider use.

## Ask 5. Check demand every week, and act within 1 to 2 weeks when it runs 20% over forecast

![Reaction speed](figures/p6_08_reaction_speed.png)

| Forecast raised after | Demand lost | Sales won back against never | Extra orders over 12 weeks | Busiest week of orders |
|---|---|---|---|---|
| 1 week | 8.6% | 4.0M | 8.3M | 1.9 times the run rate |
| 2 weeks | 9.2% | 3.6M | 7.9M | 1.8 times |
| 4 weeks | 10.2% | 2.8M | 7.0M | 1.6 times |
| 8 weeks | 12.4% | 1.0M | 5.1M | 1.6 times |
| Never | 13.6% | 0 | 0 | 1.2 times |

Demand 20% above forecast loses 13.6% of demand if nobody notices. Each week before planners raise the forecast costs about half a point of demand, 0.4 million units. A monthly check alone would notice after up to 4 weeks, so the weekly exception check does the work.

Reacting has a supply price. Raising the forecast moves every item's order target at once, so the week after the change asks for 1.8 to 1.9 times the run rate in orders. If supply cannot flex that far, the benefit shrinks to what can ship. That is a question for the supply review, and the simulation did not cap supply to test it.

* **Recommendation:** hold the weekly exception check from the cycle diagram, with a trigger of two weeks of sales 20% above forecast on an item or a category. Both the 20% and the two weeks are proposed settings.
* **Owner:** demand and supply planning.
* **What would change it:** a supply review showing that supply cannot flex to the 1.6 to 1.9 times the run rate that a quick reaction needs, in which case the response moves from speed to a staged build.

![The S&OP cycle](figures/p6_09_sop_cycle.png)

## What the package does

Asks 1 to 4 together keep the 95% target, halve late deliveries, lock the calendar and widen the review. In the simulation that lifts the share of demand filled from 92.4% to 94.0%, orders 66.5 million units over 12 weeks (5.4% under the recent run rate), and needs 7.7% headroom over the run rate in the busiest week. The calendar lock lowers the safety stock the plan holds by about 0.5 million units, a saving that was measured on its own and sits outside the simulated 94.0%. Ask 5 only draws on supply when demand runs high.

No capital figure is attached. The data holds no prices, so the value of the extra 1.6 points filled is not priced here.

## How far the numbers can be trusted

### If the simulated inputs are wrong

Lead times, late deliveries and starting stock are made up, so a careful reader asks whether the recommendations depend on them. They were tested. Each simulated input was moved in turn, with the same demand errors and the same random draws, and the key options were rerun. The runs are in `outputs/sop/sensitivity_runs.csv`.

![A 99% target costs 1.1 to 3.5 units of stock per unit won back](figures/p6_11_sensitivity_of_simulated_inputs.png)

| Setting | Demand lost at a 95% target | Average stock held per unit won back, 95% to 99% | Share of loss from late deliveries | Points lost per week of delay |
|---|---|---|---|---|
| Half as many late deliveries | 6.0% | 2.4 | 31% | 0.44 |
| As simulated (base case) | 7.6% | 1.8 | 46% | 0.54 |
| 50% more late deliveries | 9.1% | 1.5 | 55% | 0.60 |
| Twice as many late deliveries | 10.5% | 1.3 | 61% | 0.65 |
| Lead times 1 week shorter | 9.1% | 1.1 | not run | 0.54 |
| Lead times 1 week longer | 7.6% | 3.5 | not run | 0.51 |
| Half the starting stock | 10.7% | 2.0 | not run | 0.53 |
| 50% more starting stock | 7.0% | 1.8 | not run | 0.55 |

What held in all eight settings:

* A 99% target cost more stock per unit won back than a 97% target did, and a 97% target cost more than a 95% target. The service steps keep their order, so Ask 1 stands.
* The planner queue covered 11% to 12% of expected lost units, and the queue plus the top 50 stockout items covered 20% to 22%. Ask 4 stands.
* A 20% demand rise that nobody notices lost more sales than one noticed after a week, and each week of delay cost 0.4 to 0.6 points of demand. Ask 5 stands.
* Late deliveries caused between 31% and 61% of lost sales at the late rates tested. Ask 2 stands, and its size depends on the real late rate.

What moved was the level. Demand lost at a 95% target ranged from 6.0% to 10.7%. A quick reaction to a demand rise asked supply for 1.3 to 2.4 times the run rate in the busiest week. The first number to replace with a real record is the late delivery rate, followed by lead times. Ask 3 rests on the Phase 5 calendar replay and is not changed by these runs, but its stock saving is zero for any range whose replenishment window is 2 weeks or less.

The same settings and their effect on each ask are listed in `docs/limitations_register.md`, next to the real record that would remove each limit.

### What each option would have to be worth

The project assumes no price. A trade off can still be stated as a ratio that needs none. Call the value of one unit of sales that would be lost *m*, and the cost of holding one unit of stock for the period *h*. An option that holds *S* extra units of stock on average over the period to win back *W* units of sales pays when m divided by h is above S divided by W. S divided by W is the break even ratio. *S* is the stock actually held on average in the simulation, not the rise in the safety stock target, because the target is a level to order up to and holding cost is charged on stock held. Finance can set the ratio against its own ratio of margin to holding cost. Until it does, the ratios are trade offs in units and not profit thresholds.

| Step | Extra stock held on average | Sales won back | Break even ratio |
|---|---|---|---|
| 95% to 97% | 1.5 million units | 1.1 million units | 1.3 |
| 97% to 98% | 1.4 million units | 0.8 million units | 1.8 |
| 98% to 99% | 2.4 million units | 0.9 million units | 2.6 |
| 99% to 99.5% | 3.1 million units | 0.7 million units | 4.5 |

*Example.* If finance finds that a lost unit is worth about 3 times the cost of holding a unit over the period, the steps to 97%, 98% and 99% pay, and the step to 99.5% does not. If it is worth 5 times, every step pays.

The same ratio reads across the other asks (`outputs/sop/break_even_ratios.csv`). Holding stock to match a halving of late deliveries takes 1.3 units of stock held on average for each unit won back (1.8 counted against the safety stock target), so a delivery programme pays when it costs less than holding that stock for the period. A quick reaction to a demand rise ships about 2.1 extra units for each unit of sales won back, which is the supply the option needs. The ratios use the 12 simulated weeks. Stock keeps protecting after week 12, so for stock they are a ceiling on the break even, and the figure over a longer view is lower.

### Orders in whole lots

The simulation lets an order be any size. A real order often has a minimum or must be a whole number of cases. Ordering in whole lots of one week of an item's average forecast lifts the average stock held from 1.1 to 1.45 weeks of cover and the share of demand filled from 92.4% to 94.6%, and cuts orders from 11.8 to 10.5 per item over 12 weeks. A lot acts like extra safety stock, so the stock figures in this memo are a floor for items that are ordered in cases. See `reports/phase5_inventory.md`.

## Questions for the business

* What are the real delivery records and lead times by supplier? Simulated late deliveries explain 46% of the lost sales, so real on time in full figures would move this memo more than anything else.
* What is the supply ceiling by week for the range, and how far above the recent run rate can it flex? The memo shows requirements, and capacity settles which ones are feasible.
* How often do promotions change after they are agreed? That sets the lock that holds.
* Are prices, margins and holding costs available? They would price the 4 points of sales behind Ask 1 and allow class service targets to be tested.
* What does a planner review in a week? The 130 item list is a setting that this answers.
* Is the plan 4% under recent sales intended? The demand review should say so before supply plans to it.

## Limits

* Lead times, late deliveries and starting stock are simulated. The level of every result depends on them, and comparisons between options hold more firmly than the levels.
* Supply is not capped, so the memo shows what each option requires. A real ceiling would turn some requirements into shortages.
* Item errors in the simulation are drawn independently, so the total across items moves less than it would if a shock hit every item together. A heat wave that lifts drinks across every store at once is an example of such a shock. The demand scenarios stand in for them.
* The weekly shape of orders in the first weeks leans on the simulated starting stock, which is made up. Totals and differences between options carry the message more than a single week.
* The calendar saving and the lean reduction are upper bounds, because the backtest promotions ran as agreed.
* The stockout list and the planner queue use different yardsticks, units of expected loss and units at stake. Coverage figures compare them on expected lost units only.
* The account's stock is one pool per item, so a shortage in one store while another has spare stock is not modelled.
* No prices, costs or holding costs are assumed anywhere.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| The 12 week forecast (Phase 3) and the promotion findings (Phase 4) | The demand plan read against the recent run rate (`outputs/sop/supply_requirement_by_week.csv`) | The supply review in the monthly cycle |
| Safety stock, scenarios and the stockout list (Phase 5) | Five asks, each sized in units (`outputs/sop/ask_summary.csv`) | The executive S&OP meeting |
| The planner queue (Phase 4) | One weekly list of 130 items | The weekly exception check in `docs/sop_framework.md` |

## What goes to the next phases

* **Phase 7, Power BI.** The data model for the S&OP page uses `outputs/sop/ask_summary.csv`, `supply_requirement_by_week.csv`, `supply_requirement_by_family.csv` and `planner_and_stockout_coverage.csv`, beside the Phase 5 tables.
* **Phase 8, case study.** The five asks, the reconciliation chart and the service target trade off carry the 6 slide story.
