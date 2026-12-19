# Phases 5, 6 and 7 in plain words

A guide for someone who has read `docs/plain_guide_phases_1_to_3.md` and `docs/plain_guide_phase_4.md`. Part 1 covers Phase 5 (stock), Part 2 covers Phase 6 (the decision memo), Part 3 covers Phase 7 (the Power BI cockpit) and Part 4 checks the eight business questions. Read each part from the top once. After that, use the headings to find what you need.

A word on who decided what. At each fork I laid out the options with a recommendation and a reason, and you chose. Those choices are in `docs/decision_log.md` as D40 to D44 (Phase 5) and D45 to D48 (Phase 6).

## Words to know first

| Word | Plain meaning |
|---|---|
| Safety stock | Extra stock held on top of the forecast, so a busy week does not empty the shelf. |
| Service target | The chance of getting through a replenishment window without running out. 95% means 19 windows in 20. |
| Fill rate | The share of demanded units that were available. A 92.4% fill rate means 7.6 units in every 100 were lost. |
| Lead time | How many weeks pass between placing an order and having the stock. |
| Replenishment window | The lead time plus the one week between orders. Stock must cover demand over the whole window. |
| Order up to policy | Each week, order enough to bring stock plus orders on the way back up to a target. |
| Weeks of cover | Stock divided by a week of average demand. Two weeks of cover lasts two average weeks. |
| Weeks of supply | A week of the recent run rate, 5.86 million units. Used to size how much supply an option asks for. |
| Run rate | The average weekly units sold over the last 12 complete weeks. |
| Lost units | Demand that stock could not meet. In a grocery aisle the customer leaves and does not return, so it is gone. |
| Simulated | Made up by a rule and labelled. Every simulated column starts with `sim_`. |
| S&OP | Sales and operations planning. A monthly meeting where demand and supply plans are reconciled and leadership decides. |
| Ask | One decision put to leadership, with options, a recommendation and an owner. |

## Part 1. Phase 5: how much stock, and where will it run out?

### 1.1 The job in one sentence

The forecast says how many units will sell. A shopkeeper also has to decide how many to keep in the back room, knowing the forecast will be wrong and the delivery might be late.

Picture the tuna again. The forecast is 100 tins a week and the order takes two weeks to arrive. Stock for 200 tins covers the forecast. If a busy week sells 140, the shelf is empty before the delivery lands. The extra tins held for that week are the safety stock. Phase 5 works out how many extra tins, for every one of 3,859 items.

### 1.2 What is real and what is made up

This is the most important thing to know about Phase 5 and Phase 6.

| Input | Real or simulated | Why |
|---|---|---|
| Demand | Real | From the history |
| How wrong the forecast was | Real | From the Phase 3 backtest on 8 past forecast dates, 12 weeks ahead |
| Promotion calendar and promotion effect | Real | Phases 3 and 4 |
| Lead times | Simulated | The data holds none. Perishables 1 week, shelf stable items 2 weeks, non food 4 weeks |
| Late deliveries | Simulated | The data holds no supplier records. Perishables 10% late, shelf stable 20%, non food 30% |
| Stock on hand today | Simulated | The data holds no stock levels. Between 0.5 and 2 weeks of cover |
| Prices, costs, holding costs | Not in the data | Nothing in the project assumes them |

The simulated inputs are listed in `outputs/inventory/sim_assumptions.csv`. A planning team replaces them with its own figures by editing that table. Levels such as "7.6% lost" depend on these inputs. Comparisons between options use the same inputs, so they hold more firmly than the levels.

### 1.3 Step by step

| Step | The shopkeeper's question | What gets made |
|---|---|---|
| 1 | How much extra stock buys how much service? | A service curve and the stock factors for each kind of item |
| 2 | Do promoted weeks need more? | The same factors, with and without a known promotion |
| 3 | Does the planning range hold in promoted weeks? | A coverage table |
| 4 | Where do shelves run out over the next 12 weeks? | A shipment plan, a stockout risk list and a 500 futures simulation |
| 5 | What if demand jumps or the delivery takes longer? | Seven scenarios on the same 500 futures |
| 6 | What is a longer promotion calendar worth in stock? | A saving by replenishment window |

### 1.4 How the buffer is sized

Take a window of 3 weeks. For each item, look at how far real demand strayed from the forecast over every 3 week window in the backtest. The 95th percentile of those misses is the buffer for a 95% target. Items that behave alike share a factor, so the factor is read from many windows and not from one lucky item.

Two choices came out of this.

* **One target for every item (D41).** The usual alternative is 98% for A items, 95% for B and 90% for C. On this range class targets use 1.63 weeks of stock and fill 98.9% of units, and a flat 97% matches that with 1.59 weeks. Without prices every unit of stock is worth the same, and equal service for every item covers the most units for a given stock. Class targets earn their place once prices exist.
* **Allowing for known promotions (D42).** A window with a known promotion strays much further from the forecast. For a 3 week window and a 95% target, steady items need extra stock of 26% of the forecast in normal weeks and 37% when a promotion is known. Variable items need 56% and 175%.

### 1.5 How the 12 weeks are played forward

For each of 3,859 items the 12 weeks from 14 August 2017 were played 500 times. Each play draws a demand for every week (the forecast times a real historical error, so the lean and the way errors repeat carry over), draws a lead time delay for every order, starts from a simulated stock and orders each week up to a target. The result for an item is how often it ran out and how many units were lost, averaged over the 500 plays.

All scenarios use the same 500 draws. A difference between two scenarios then comes only from the scenario, and not from luck.

### 1.6 What Phase 5 found

| Finding | Number |
|---|---|
| A 95% target takes about 1.2 weeks of cover, and fills 98.3% of units on dates the rule had not seen | 1.2 weeks |
| 99% takes 2.1 times that stock | 2.5 weeks of cover for 99.5% fill |
| Promoted weeks need about three times the buffer on variable items | 56% against 175% of forecast |
| Base case over 12 weeks | 92.4% filled, 7.6% lost |
| Share of the loss from simulated late deliveries | 46% |
| Stockouts build from week 3 | 12% to 15% of items short each week |
| Grocery I and beverages | 56% of lost units |
| Loss by kind of demand | Steady 6.1%, variable 14.6%, lumpy 19.6% |
| Lead time two weeks longer, nobody told | 31.7% lost (12.0% if planned for) |
| Calendar known 4 weeks ahead, items with a 2 week lead time | 10% less safety stock |
| Calendar known 8 weeks ahead, items with a 4 week lead time | 23% less safety stock |

### 1.7 The charts

| Chart | What you see | How to read it |
|---|---|---|
| `p5_01` service against stock | Service rises with stock and flattens | Each extra point of service costs more stock than the one before |
| `p5_02` promoted weeks need more stock | Pairs of bars, normal against promoted | The gap is widest on variable and lumpy items |
| `p5_03` service in promoted windows | Service with and without the promotion allowance | With the allowance, promoted windows land near the target |
| `p5_04` range misses promoted weeks | Share of outcomes inside, above and below the range | In weeks 3 to 12 promoted weeks miss on the high side, the side that empties shelves |
| `p5_05` where lost sales come from | Three bars added one at a time | Demand error alone loses 4.0%, delivery lateness takes it to 7.6% |
| `p5_06` stockout risk by week | Share of items short by week | Under 1% in week 1, 12% by week 3 |
| `p5_07` lost units by category | Bars by category | Grocery I and beverages are the biggest |
| `p5_08` items most at risk | The top items by expected lost units | Mostly A items, and half beverages |
| `p5_09` one item projection | One promoted produce item over 12 weeks, with a range of outcomes | A single item can look fine on average and still run out about one future in seven |
| `p5_10` scenarios | Lost share for each scenario | The unplanned longer lead time is the worst |
| `p5_11` cost of longer lead times | Safety stock by scenario | Planning for 2 weeks longer needs 1.9 times the stock and still loses more |
| `p5_12` calendar saves stock | Saving by window and calendar length | The calendar has to reach at least as far as the window |

### 1.8 What to take away

* A buffer costs more with every point of service. Say what a point costs before asking for one.
* A lead time change that does not reach the order policy is the costliest event in the whole study.
* In the simulation, late deliveries explain nearly half of the lost sales. Real delivery records are the first thing to ask for.
* Safety stock does not fully offset a lead time two weeks longer. Fill rate still falls to 88.0%.

## Part 2. Phase 6: what should leadership approve?

### 2.1 The job in one sentence

Phase 5 produced many options. Phase 6 picks the ones worth putting to leadership, sizes each in units, and makes a recommendation with an owner and the reason.

### 2.2 The three choices you made

| Choice | You chose | The reason |
|---|---|---|
| How to show supply | The requirement, with no capacity assumed (D45) | The data holds no capacity. A made up ceiling would decide the answers. |
| How many asks | Five, ranked (D47) | Five fit one page, and each has one owner |
| Format | Markdown in the repo | It sits beside the numbers and charts |

### 2.3 Reconciling demand and supply

A demand plan and a supply plan have to meet. With no capacity in the data, the project compares the plan with the run rate: what the same shelves sold per week over the last 12 weeks, 5.86 million units.

* The 12 week plan is 67.6 million units, 3.8% under the run rate.
* Weeks 8 and 12 run 4.9% and 6.2% above it. They hold the first days of October and November, the pay cycle peak found in Phase 1.
* Cleaning (7.3% under) and home care (6.4% under) sit furthest below recent sales among the large categories.
* The base order plan is 65.5 million units, 6.8% under the run rate, and its busiest week is 6% above it.

A plan 4% under recent sales is a question for the demand review. The model follows recent weeks that held no month start, which were weaker than the 13 week average.

### 2.4 The five asks

| Ask | Recommendation | Key numbers | Owner |
|---|---|---|---|
| 1. Service target | Keep 95% for every item | 99% holds 2.1 times the safety stock (13.3 million against 6.3 million units) to win back 4.2 points of demand | Demand planning lead |
| 2. Delivery and lead times | Share delivery records, aim to halve late deliveries, pass every lead time change to the order policy at once | Halving late deliveries is worth 2.0 million units of stock. A lead time 1 week longer loses 19.3% if the policy is not told and 7.6% if it is | Supply planning lead and logistics |
| 3. Promotion calendar | Lock 8 weeks ahead for promoted items, 4 weeks at the least | A 4 week lock frees about 0.5 million units of stock. At 8 weeks the low lean on promoted weeks falls from 17% to 10% | Sales and key account |
| 4. Planner time | One weekly list of 130 items, log every override, no blanket multiplier | The queue covers 12% of expected lost units. The queue plus the top 50 stockout items covers 21% | Demand planning lead |
| 5. Reaction speed | Check demand every week and act within 1 to 2 weeks when it runs 20% over forecast | Each week of delay costs about half a point of demand (0.4 million units) | Demand and supply planning |

Together asks 1 to 4 lift the simulated fill rate from 92.4% to 94.0%, with orders 5.4% under the run rate and a busiest week 7.7% above it.

### 2.5 Two results worth remembering

* **A 95% target does not mean 5% of units are lost.** The target is the chance of covering demand in one replenishment window, and in the safety stock backtest it filled 98.3% of units. The simulation loses 7.6% because it adds late deliveries and a random starting stock. With late deliveries removed, the same stock loses 4.1%. A higher target buys stock against a problem that delivery reliability addresses more directly.
* **Reacting fast has a supply price.** A quick reaction to a demand rise, or planning for a longer lead time, makes the order policy re-target every item at once. That asks supply for 1.6 to 3.8 times the run rate in one week. A staged build was not tested, and the memo says so.

### 2.6 How to read "weeks of supply"

An option that orders 10.4 million extra units over 12 weeks needs 10.4 divided by 5.86, which is 1.8 weeks of the current supply. It is a way to say how large an ask is without a capacity figure. Whether supply can deliver it is a question the memo sends to the supply review.

### 2.7 The charts

| Chart | What you see | How to read it |
|---|---|---|
| `p6_01` plan against recent sales | The 12 week plan as a line against a dashed line for the run rate | Most weeks sit under the line, weeks 8 and 12 sit above |
| `p6_02` by category | Plan against recent sales by category | Cleaning and home care are furthest under |
| `p6_03` what each ask needs from supply | Extra orders for each option in weeks of supply | A 99% target is the largest ask on supply |
| `p6_04` service target trade off | Stock against lost share for six targets | The curve flattens, each step wins less |
| `p6_05` delivery reliability | Three delivery options and the stock that matches a halving | Fixing delivery beats holding stock for it |
| `p6_06` calendar lock | Stock saved and lean removed by lock length | Stock saved levels off at 4 weeks, lean keeps falling |
| `p6_07` planner time | Coverage of expected lost units by review list | Adding 30 stockout items lifts coverage from 12% to 21% |
| `p6_08` reaction speed | Lost share by weeks before reacting | About half a point per week |
| `p6_09` S&OP cycle | The monthly cycle in five steps with a weekly check | Which part of the project feeds which step |
| `p6_10` five asks | The five asks in one table | The one page to show leadership |

### 2.8 The framework

`docs/sop_framework.md` describes the monthly cycle: product review, demand review, supply review, pre S&OP, executive S&OP and a weekly exception check. The roles are generic, because the project does not know the organisation. The triggers, step timings and the 130 item list are proposed settings and are marked as settings.

### 2.9 What to take away

* A recommendation has four parts: the options in units, one choice with the reason, an owner and what would change the answer.
* Say what is simulated before quoting a level.
* Show requirements when capacity is unknown, and ask for the ceiling.

## Part 3. Phase 7: the Power BI cockpit

### 3.1 The short answers

* **Do you build it in Power BI?** Yes. Power BI Desktop is free and runs on Windows. A .pbix report cannot be produced from code, so what I built is the spec and the data.
* **Which files do you export?** Nothing needs exporting from Power BI. The project has already exported 29 tables into `powerbi/data/` (5.5 MB in all). You import them with Get data, Text/CSV.
* **What do you export from Power BI afterward?** The finished report as a .pbix saved in the repo, and a PDF or screenshots of the five pages for the case study in Phase 8.

### 3.2 What a cockpit is for

The Phase 6 memo is read once a month. A cockpit is used every week. It lets a planner pick a category and see the forecast with its range, the stockout risk list, the queue and the scenarios, without asking anyone. It does not hold new answers. It holds the answers already found, in a form that filters.

### 3.3 The data model in one picture

Three small tables describe things: `dim_item` (4,035 items with class and treatment), `dim_family` (33 categories) and `dim_week` (126 weeks, history and forecast). Everything else holds numbers and links to one or more of those three.

A slicer on category then filters the forecast, the stock plan, the queue and the supply tables at once. Think of the three dimension tables as the three questions you can always ask of a number: which item, which category, which week.

Category names differed across files in capitalisation and one comma. The export fixes that, and a check stops the export if any item, category or week in a number table is missing from its dimension table.

### 3.4 Which file feeds which page

| Page | Question | Files |
|---|---|---|
| 1. Forecast | What will we sell and how sure are we? | `fact_forecast`, `fact_history_family_week`, `fact_item_accuracy`, `fact_forecast_accuracy_by_horizon` |
| 2. Promotions and planners | Which promotions matter and which items need a person? | `fact_promo_uplift`, `fact_forecast_value_added`, `fact_promo_split_weekly`, `fact_planner_queue` |
| 3. Stock | Where will we run out and how much safety stock is that? | `fact_shipment_plan`, `fact_stockout_risk`, `fact_service_curve` |
| 4. Scenarios | What if demand rises or lead times lengthen? | `fact_scenarios`, `fact_scenarios_by_week` |
| 5. S&OP decisions | What should leadership approve? | `fact_supply_by_week`, `fact_supply_by_family_week`, `fact_asks`, `fact_option_runs`, `fact_calendar_lock`, `fact_list_coverage` |

### 3.5 Build it in order

1. **Load.** Get data, Text/CSV, select every `.csv` in `powerbi/data/`, then Transform data. Set every `week_start` column to the Date type. Close and apply.
2. **Relate.** In Model view, create the relationships listed in section 3 of `powerbi/README.md`. All are one to many, single direction, from the dimension to the number table.
3. **Measure.** Create a table called `_Measures` and paste in the measures from section 4 of `powerbi/README.md`.
4. **Check.** Put each measure in a card and compare it to the check value written beside it. `Forecast Units` should read 67.6 million, `WAPE` 21.1%, `Plan vs Run Rate %` minus 3.8% and `Expected Lost Units` 5.22 million. If a card does not match, a relationship is wrong or a date column is still text.
5. **Page.** Build the five pages from the layout table, one message per page. Use one blue for the figure being discussed and grey for the rest.
6. **Label.** Put a text box on pages 3 to 5: lead times, late deliveries and starting stock are simulated.
7. **Save and export.** Save the .pbix into the repo, then File, Export, PDF for the case study.

### 3.6 Why a few details are as they are

* **The run rate is read from the supply table.** Summing the history over the last 12 weeks gives 5.98 million a week, because the history covers every store of each item, and the run rate covers the shelves the forecast covers (5.86 million).
* **7.7% and 7.6%.** The item level stockout table divides lost units by the forecast and gives 7.7%. The scenario table divides by simulated demand and gives 7.6%. Quote 7.6% from `fact_scenarios`.
* **Lean carries a sign.** Minus 3.2% means the forecast sat below what sold. The measure's name should carry that in the report.
* **No money measures.** No prices exist in the data, so the cockpit has none.

### 3.7 What to take away

* A cockpit holds answers that already exist. If a number is wrong in Power BI, check the relationship and the data type first.
* Tie every card to a check value from the reports.
* Keep the simulated label on screen wherever a simulated level appears.

## Part 4. Have all eight questions been answered?

Yes. Each has an answer and the charts that prove it. They are collected, one folder per question, in `reports/proof_by_question/`. Each folder holds the charts in reading order and a page `00_answer.md` with the answer in plain words.

| Question | Folder | Status |
|---|---|---|
| What should we sell over the next 4 to 12 weeks? | `Q1_what_will_we_sell_next_12_weeks` | Answered, at item level with ranges |
| Which items are consistently underforecast? | `Q2_which_items_are_underforecast` | Answered: 120 items lean low, and promoted weeks beyond week 2 |
| How much extra demand do promotions create? | `Q3_how_much_extra_demand_do_promotions_create` | Answered for daily sellers, with limits on slower shelves |
| Which items need a planner? | `Q4_which_items_need_a_planner` | Answered, with simulated override hit rates |
| Where will we run out of stock? | `Q5_where_will_we_run_out_of_stock` | Answered on simulated lead times and stock |
| How much safety stock should we carry? | `Q6_how_much_safety_stock` | Answered in units and weeks of cover |
| What if demand rises 20% or lead times lengthen? | `Q7_what_if_demand_rises_or_lead_times_lengthen` | Answered on simulated lead times |
| What should leadership approve this cycle? | `Q8_what_should_leadership_approve` | Answered as five ranked asks |

"Answered" means the question has a number, a chart and a stated limit. It does not mean the result is final. Four limits run through the answers.

* No prices, costs or capacity exist in the data, so nothing is in money and supply is a requirement.
* Lead times, late deliveries and starting stock are simulated.
* Planner hit rates are simulated, because no override record exists.
* The calendar results are upper bounds, because backtest promotions ran exactly as agreed.

## Part 5. Extra checks added after the first build

Five checks were added to answer the questions a careful reviewer asks. Each has its own files and chart.

| Check | The question | What was found |
|---|---|---|
| Sensitivity of the simulated inputs (`src/sop_sensitivity.py`, chart `p6_11`) | The lead times, late deliveries and starting stock are made up. Do the recommendations depend on them? | Eight settings were tried, moving one input at a time. The order of the service steps and the direction of Asks 1, 4 and 5 held in all of them. The level moved: demand lost at a 95% target ran from 6.0% to 10.7%, and the share caused by late deliveries from 31% to 61% |
| Break even ratios (`src/sop_breakeven.py`) | Without a price, how can a finance reader judge a trade off? | Each option is stated as units of stock per unit of sales won back. A 99% target holds 1.8 units of stock, counted as the stock held on average, per unit won back (2.5 counted against the safety stock target), and the step from 98% to 99% costs 2.6 |
| Order lots (`src/order_rules.py`, chart `p5_13`) | What if orders must come in whole cases? | A one week lot lifts average stock from 1.1 to 1.45 weeks of cover and the fill rate from 92.4% to 94.6%. A lot acts like extra safety stock |
| Scaled error (`src/forecast_scores.py`, chart `p3_15`) | Does the champion still win when slow sellers count as much as big sellers? | It wins on variable series and not on occasional or lumpy ones, which are about 3% of units |
| Range scores (`src/forecast_scores.py`, chart `p3_16`) | Does a better forecast give a tighter range? | Yes. For the same coverage the champion's range is 8% narrower for one item in one store and 19% narrower for one item across the account |

*Example of a break even ratio.* A 99% target costs 2.6 units of stock, counted as stock held on average over the 12 weeks, for each extra unit of sales won back over the 98% target. If finance finds that a lost unit is worth 2 times the cost of holding a unit for the period, that step does not pay. If it is worth 3 times, it does.

*Example of an order lot.* An item sells 100 a week and the policy wants to order 130. With a one week lot of 100 units it orders 200. Over a year that means fewer orders and more stock on hand.

Every limit, with its size and the record that would remove it, is in `docs/limitations_register.md`.

## Check yourself

1. Why does a 99% service target hold 2.1 times the stock of 95% and win back only 4 points?
2. Why do all scenarios use the same 500 draws?
3. Which input explains 46% of the lost sales in the base case, and is it real or simulated?
4. What does "1.8 weeks of supply" mean for the 99% target?
5. Why did the memo recommend 130 items for a planner and not the 100 item queue?
6. Which folder do you import into Power BI, and which column type must you set after loading?
7. Why does the run rate come from `fact_supply_by_week` and not from the history table?

Answers.

1. Each extra point of service needs a wider slice of rare, large misses, so the stock climbs faster than the service. Going from 95% to 99% takes safety stock from 6.3 million to 13.3 million units and recovers 4.2 points of demand.
2. A difference between two scenarios then comes only from the scenario, and not from luck in the draws.
3. Late deliveries. They are simulated, so real delivery records would change the answer more than any other input.
4. The option orders 10.4 million extra units over 12 weeks, which equals 1.8 times the 5.86 million units sold in a recent week.
5. The queue is ranked on promotion, lean and lift checks and misses some large stockout risks. Adding the top 50 stockout items lifts coverage of expected lost units from 12% to 21%.
6. `powerbi/data/`. Set every `week_start` column to Date.
7. The history table covers every store of each item and gives 5.98 million a week. The supply table covers the shelves the forecast covers and gives 5.86 million, the figure the plan is compared with.

## Where things live

| What | Where |
|---|---|
| Phase 5 code | `src/safety_stock.py`, `src/calendar_value.py`, `src/inventory_inputs.py`, `src/inventory_sim.py` |
| Phase 5 report | `reports/phase5_inventory.md`, results in `outputs/inventory/` |
| Phase 6 code | `src/sop_options.py`, tests in `tests/test_sop_options.py` |
| Phase 6 memo and framework | `reports/phase6_sop_decision_memo.md`, `docs/sop_framework.md`, results in `outputs/sop/` |
| Phase 7 export | `src/powerbi_export.py`, tests in `tests/test_powerbi_export.py` |
| Phase 7 tables and spec | `powerbi/data/`, `powerbi/README.md` |
| Proof for each question | `reports/proof_by_question/`, rebuilt with `python -m src.proof_pack` |
| Charts | `reports/figures/` (`p5_01` to `p5_12`, `p6_01` to `p6_10`) |
| Why each choice was made | `docs/decision_log.md` |

To rebuild Phase 6, 7 and the proof folder:

```
python -m src.sop_options
python -m src.powerbi_export
python -m src.proof_pack
python -m pytest
```
