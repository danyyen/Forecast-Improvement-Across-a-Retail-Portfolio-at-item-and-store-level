# Phase 4: What a promotion adds, how far to trust the forecast around it, and where a planner should look

## Read this first

**The question.** When the account agrees a promotion, how many extra units will it sell, how far can we trust next week's forecast, and which items should a planner look at first?

**Who it is for.** Planners, sales and key account teams, and leaders who want to know what a promotion really adds. No statistics background is needed. A plain language walk through of this phase, with a reading of every chart, is in `docs/plain_guide_phase_4.md`.

**What to read before it.** `reports/phase3_forecasting.md` for the forecast this phase opens up, and `reports/phase2_segmentation.md` for the item labels. Technical words are explained in `docs/glossary.md`.

**What it hands to the next phase.** A promotion effect for the next two weeks, a measure of where the forecast leans low, a ranked queue of 100 items, and the value of knowing the promotion calendar earlier. Phase 5 uses them to size safety stock, and Phase 6 turns the calendar finding into a recommendation.

**The idea in one paragraph.** Picture a shopkeeper whose tuna normally sells 100 tins a week. A promotion is agreed for next week. Order 100 and the shelf is empty by Wednesday. Order 300 and tins are left for months. This phase works out where between those two numbers the answer sits.

A heavy promotion lifts the weekly sales of a shelf that sells every day by about 57%, and a light one by about 15%. Promotions agreed for the next two weeks add 327,199 units in the first week and 350,460 in the second, about 7% of the forecast. The forecast still leans low in promoted weeks, and the largest gap sits in the weeks beyond the two week promotion plan. A short list of 100 items holds 36% of the units at stake for a planner.

The work covers 100,579 shelves (one item in one store) and 10.6 million shelf weeks, from 8 June 2015 to the week of 7 August 2017. A light week has 1 to 3 promoted days and a heavy week has 4 to 7. The data holds no prices, costs or trade spend, so every result is in units and percent. How much a promotion earns is a question this project cannot answer, and it says so.

Two measures carry the results. A third word, *baseline*, means what a shelf would sell without a promotion. It cannot be seen directly, so every method here estimates it.

* **Lift.** How far a promoted week sits above what the same shelf sells in a normal week. A lift of 57% means 157 units where the normal week is 100.
* **Lean.** Whether a forecast sits above or below what sold. A forecast 15% low is 15 units short for every 100 sold, which empties shelves in exactly the weeks a promotion draws customers in.

Reproduce it with `python -m src.promo_uplift`, `promo_split`, `forecast_value`, `plan_visibility`, `planner_queue`, `adjustment_log` and `planner_sim`. The walkthroughs are `walkthroughs/07_promo_uplift.py` to `10_planner.py`, and every choice is in `docs/decision_log.md`, entries D31 to D39. A plain language guide is `docs/plain_guide_phase_4.md`.

## What each business question rests on

| Question | Answer in one line | Visual proof |
|---|---|---|
| How much extra demand do promotions create? | About 57% in a heavy week and 15% in a light week for daily sellers | Findings 1 to 4: `p4_01` to `p4_04` |
| What should we sell in the next weeks, and how much of it is promotion? | 6.5% and 6.9% of the next two weeks is promotion | Finding 5: `p4_05`, `p4_06` |
| Where does the forecast fall short? | Low in promoted weeks, and most beyond the promotion plan | Findings 6 and 7: `p4_07` to `p4_11` |
| Which items need a planner? | A queue of 100 items holds 36% of the units at stake | Finding 8: `p4_12`, `p4_13` |
| Do planner overrides help? | Only above about 60% to 73% right, so small, targeted and logged | Finding 9: `p4_14`, `p4_15` |

## Nine findings

**1. A heavy promotion lifts a daily seller about 57%, and a light one about 15%.**
A daily seller is a shelf that sells on 6 or 7 days in at least 85% of its weeks. These are 28% of shelves and 64% of the units. The first full run across all shelves gave 102% for a heavy week, which looked too large to use. Splitting the shelves by how often they sell showed why.

![Lift by how often a shelf sells](figures/p4_01_uplift_by_selling_frequency.png)

A shelf that sells on a few days a week may be empty, poorly placed or not stocked on its normal days. A promotion brings stock and a display, so its sales jump partly because the product is finally there. The sales file has no stock levels, so that share cannot be measured. Daily sellers are on the shelf almost every day, so their lift is the closest read of a real change in demand. The slower groups stay in the chart as larger numbers that include stocking.

**2. Two different methods land within 5 points of each other.**
A *regression*, a standard statistical method that separates a shelf's own usual level from the mood of the week shared by every shelf and from the effect of the promotion, compares each promoted week with the same shelf's normal level after allowing for weeks that were busy for every shelf. A before and after check compares each heavy promotion with the 4 normal weeks before it. For the first week of a heavy promotion on daily sellers they give 48% and 43%.

![Two methods agree](figures/p4_04_two_methods_agree.png)

The typical single promotion lifts 33%, and 22% of promotions show no lift at all. A promotion is a bet, and about one in five does nothing on the shelf. The later weeks of a promotion run lift about 61%, because a promotion that starts part way through a week has fewer promoted days in its first week.

**3. Categories respond very differently, and some cannot be read.**
Among daily sellers a heavy week lifts personal care 71%, home care 64%, cleaning and beverages 59%, grocery I 58%, dairy 47%, frozen foods 38% and bread and bakery 37%. Steady shelves lift 44% and variable shelves 126%, so the kind of demand matters as much as the category.

![Lift by category](figures/p4_02_uplift_by_category.png)

Produce has 2 daily sellers out of 2,170 shelves, deli 5 of 1,448 and home and kitchen I none. They have no clean read. The first run showed 957% for produce, which fits a category promoted almost all the time and so with almost no normal weeks to compare with. That number is used nowhere.

**4. Daily sellers show no dip after a promotion, and slower shelves do.**
Promotions can pull sales forward from the weeks around them. On daily sellers the week before is about 1% below normal and the week after about 5% above. Slower shelves sell 9% to 21% less in the week after.

![The week after a promotion](figures/p4_03_week_after_a_promotion.png)

The dip fits stock running down on those shelves. The data has no stock levels, so that explanation is untested. Across daily sellers, promotions add about 4.7% to the units sold once the weeks around them are counted.

**5. About 7% of the next two weeks is promotion, and the split adds up exactly.**
The forecast knows the promotions agreed for the next two weeks and nothing beyond. The champion model (the machine learning forecast chosen in Phase 3) was run twice for those weeks, once with the agreed promotions and once with every promoted day removed. The first run reproduces the production forecast to within 0.0002 units across 279,902 series weeks. The difference between the runs is the promotion effect.

![Where the promotion volume sits](figures/p4_05_promotion_volume_by_category.png)

Promotions add 327,199 units in the week of 14 August 2017 (6.5% of the forecast) and 350,460 in the week of 21 August (6.9%). Grocery I and produce hold 48% of the promotion volume and the 100 biggest items hold 39%. The split covers 139,951 series, which is 93% of the forecast units, because new items on a flat average have no split.

Is the promotion effect believable? Three measures were set side by side for a heavy week.

![Three measures of lift](figures/p4_06_three_measures_of_lift.png)

On daily sellers the shelf regression gives 57%, the forecast model 55% and each series' own normal level 54%, and 90% of series weeks sit within half to double the regression lift. On slower shelves the measures spread apart, and the forecast carries the lowest of them. The regression runs high there for the stocking reason in finding 1, so the model's figure is the cautious one, and nothing here shows it is wrong.

**6. Machine learning adds 3.5 points to a good simple average, and the promotion plan adds 5 points in heavy weeks.**
*Forecast value added* is the accuracy a layer of the forecasting setup gains over the one before it, a way to see which layers earn their keep. The ladder runs from repeating last week (56.8% accuracy for one item in one store) to the benchmark average (63.5%), then machine learning on history (65.7%), with the calendar (66.6%) and with the promotion plan (67.0%).

![What each layer adds](figures/p4_07_forecast_value_added.png)

In weeks 1 and 2, where the plan is known, it adds 5.1 points in heavy promoted weeks, 1.1 in normal weeks and nothing in light promoted weeks. In heavy promoted weeks the benchmark average scores worse than repeating last week (52.2% against 55.5%), probably because an average washes out a promoted jump while last week is often inside the same promotion run.

![What the promotion plan adds](figures/p4_08_what_the_promotion_plan_adds.png)

**7. Promoted weeks are still forecast low, and the largest gap is beyond the promotion plan.**
In weeks 1 and 2 the champion sits 5% below what sold in promoted weeks and 14% below in heavy ones. By how often a shelf sells the lean is 4%, 6%, 6% and 15% low, from daily sellers to the slowest shelves.

![Promoted weeks are forecast low](figures/p4_09_promoted_weeks_lean_low.png)

Promoted weeks after week 2 hold 34% of the units, and the forecast sits 17% below what sold in them. Normal weeks in the same range are 7% high, so the two offset and the overall lean of 3% low hides a real miss.

![Promotions beyond the plan](figures/p4_10_promotions_beyond_the_plan.png)

The model cannot see promotions that far ahead and averages them into every week. A what if retrained the champion with the plan known 4, 8 and 12 weeks ahead. The result is an upper bound, because it assumes every promotion runs exactly as agreed. The two week rerun matches the stored backtest (99.5% of 2.29 million cells within 0.01 units), so the differences below are far larger than any retraining noise.

![A longer calendar cuts the low lean](figures/p4_11_plan_visibility.png)

A 12 week calendar adds under one point of accuracy overall (67.0% to 67.8%). Its value is in the lean. The low lean on promoted weeks falls from 17% to 5%, on heavy promoted weeks from 44% to 10%, and the high lean on normal weeks disappears. Each block of weeks the plan adds cuts the low lean inside that block by 11 to 13 points, and an 8 week calendar captures about 60% of the full gain. That means fewer stockouts in promoted weeks and less stock built up elsewhere, which an accuracy score understates.

**8. A queue of 100 items holds 36% of the units at stake.**
A planner has a few hours a week, and the forecast has 3,859 items. Each item gets five exposures in units for the next two weeks: promotion volume, how far the model's lift sits outside the regression's range, its forecast times its lean when it leans the same way each time, half the planning range for a new item, and its forecast when it is flagged for retirement review. An item's units at stake are its largest exposure. Items are ranked and the top 100 go on the list.

![The queue is concentrated](figures/p4_12_queue_coverage.png)

The top 100 hold 36.0% of the units at stake and 12.2% of the forecast units. 61 are there mainly for a big promotion, 23 because the forecast has leaned the same way each time and 16 because they are new items with low confidence.

![What puts items on the list](figures/p4_13_queue_reasons.png)

46 are items the automation owns, 33 are planner owned, 16 are on new item watch and 5 are fully automated. 18 sit in a category with no clean read of promotion lift, and their lines say so. The length of 100 is a setting chosen for this project and no planner capacity was measured. The list is in `outputs/planner/planner_queue_next2weeks.csv`.

**9. An override pays only above about 60% to 73% right, and a blanket rule loses accuracy.**
The data holds no real planner adjustments, so none are claimed. The adjustment log is built and tested as an empty table with scoring (`docs/adjustment_log.md`). A simulation, with every simulated column prefixed `sim_`, asks what an override would have to get right. An *override* is a planner changing the forecast by hand. A forecast changed by 10%, 20% or 30% up or down needs to move toward what sold 60%, 73% and 87% of the time to improve accuracy in promoted weeks 1 and 2. That share is the *break even hit rate*: below it the changes do more harm than good.

![How often an override must be right](figures/p4_14_override_break_even.png)

The room is small. Promoted weeks 1 and 2 hold 7.3% of the units, so a planner who was right every time with a 20% change would add 0.5 points over all weeks. Promoted weeks beyond week 2 hold 34% of the units and have more room, which a longer calendar also gives the model without a person.

A rule that multiplies promoted weeks up by the observed lean looks like a free fix. It was learned on the first four forecast dates and tested on the last four, and it lost 1.8 points of accuracy.

![A blanket rule against simulated planners](figures/p4_15_rule_versus_planner.png)

The lean comes from a few big spikes the model could not foresee. On heavy promoted weeks for daily sellers the forecast was above what sold in 57% of cases, and the worst 5% of cases hold 64% of all the units it fell short by. A multiplier lifts every week, including the many already forecast high enough. A planner's override pays when it is small, aimed at a spike the planner knows about and the model cannot, and tracked in the log against these break even rates.

## Questions for the business

* How far ahead can the account lock the promotion calendar? I assumed two weeks, the length of the plan in the data. An 8 week calendar captures about 60% of the lean reduction in finding 7, and a 12 week calendar all of it.
* Is there stock data, such as retailer inventory or out of stock flags? It would let the stocking part of the slower shelf lifts be separated from demand, which is the largest open question in findings 1 and 4.
* Do planners change forecasts today, and are those changes recorded? Starting the log in `docs/adjustment_log.md` for a quarter would show real hit rates to set beside the 60% to 73% break even points.
* How many items can a planner review in a week? The queue is set at 100 for this project.
* Are prices and trade spend available? They would turn lift into return on a promotion, which this project cannot give.

## Limits

* The clean window is June 2015 to August 2017. Promotions before April 2014 are not recorded, and the earlier years are not used.
* Lift is measured on shelves with enough history and promotions: established, at least 80 usable weeks, at least 20 normal weeks and an average of 3 units a week. Slow occasional and lumpy shelves are outside the sample.
* The headline reads daily sellers, who hold 64% of the units. Slower shelves are reported beside them and include whether the product was stocked.
* Produce, deli, home and kitchen and several small categories have almost no daily sellers and have no clean lift.
* Only weeks 1 and 2 are split into baseline and promotion, because the plan is known two weeks ahead.
* The forecast value added ladder and the what if come from the Phase 3 backtest of 650 items, 25,426 series and eight forecast dates. The champion was chosen on those dates, so the ladder carries a small optimism.
* The what if assumes promotions run exactly as agreed, so its gains are an upper bound.
* No planner overrides exist in the data. Every override result is simulated and assumes a planner who picks the right direction a set share of the time.
* No prices, costs or trade spend are assumed anywhere.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| The champion forecast and its backtest from Phase 3 | A split of the next two weeks into baseline and promotion effect (`outputs/promo/`) | Phase 5 treats the promotion effect as a known spike to build stock for |
| The item labels from Phase 2 | The planner queue of 100 items (`outputs/planner/planner_queue_next2weeks.csv`) | Phase 6 combines it with the stockout list into one weekly list of 130 items |
| The finding that the plan reaches only two weeks | The value of a longer promotion calendar | Phase 5 turns it into stock saved. Phase 6 recommends locking the calendar 8 weeks ahead |
| | The adjustment log and the break even hit rates | Phase 6 asks planners to log every override |

## What goes to the next phases

* **Phase 5, inventory.** The forecast leans 4% to 15% low in promoted weeks, so a safety stock built from the Phase 3 planning range alone is likely to be too thin there. Phase 5 checks how often the range holds in promoted weeks and sets safety stock accordingly. Slower shelves sell less the week after a promotion, which shows up as days of cover. The 8 week and 12 week calendars become scenarios.
* **Phase 6, S&OP.** The promotion calendar is a lever with a number on it. The adjustment log gives leadership a way to see whether overrides pay.
* **The planner queue** is the weekly list for the demand review.
