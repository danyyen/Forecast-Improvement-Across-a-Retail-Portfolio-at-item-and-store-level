# Phase 3: What we can forecast, how wrong we will be, and what each method costs

## Read this first

**The question.** What will the chain sell over the next 12 weeks, how wrong might we be, and which forecasting method should we trust?

**Who it is for.** Planners, analysts and leaders who rely on a forecast and want to know how good it is without reading statistics. A technical reader can use the tables and the walkthrough.

**What to read before it.** `reports/phase1_data_understanding.md` for the history and `reports/phase2_segmentation.md` for the item labels. Technical words are explained in `docs/glossary.md`.

**What it hands to the next phase.** A 12 week forecast for every active store and item, each with a low and high end, a measure of how far each forecast can be trusted, and a list of items that lean. Phase 4 opens the forecast up around promotions, and Phase 5 turns its ranges into safety stock.

**In plain words.** Adding the stores up, the forecast for one item is off by about 20 units in every 100 sold, which is 80% accurate. For one item in one store it is off by about 33 in every 100, because a single shop's week is mostly luck. That is 15% better than the best simple method at item level. The forecast runs slightly low, about 3 units in 100, so busy items need extra protection. Its ranges held 82% of the time against a target of 80%. The weak spot is products that sell in a few big orders a year, which no method forecasts well, so they need a stocking rule.

**A note on the word accuracy.** A score of 67% sounds poor until you see what it measures. The 67% is for one item in one store in one week, where luck dominates. The planning number is the 80% for one item across the whole account. The section "Why the two scores differ" below shows why with a small example.

## What was done

The forecast covers every active store and item for the next 12 weeks, 148,677 series in all. A *series* is one item in one store, so an item sold in fifty stores has fifty series. The *account* is the retailer taken as a whole.

Before any method was trusted it was tested on the past. This is called a *backtest*. It works like marking an exam without letting the student see the answers. At eight past dates, four weeks apart from 31 October 2016 to 15 May 2017, each method saw only what was known on that day, forecast the next 12 weeks, and was marked against what really happened. The test set is 650 whole items with every store that sells them, 25,426 series, and 2.3 million forecast weeks are scored per method.

Reproduce it with `python -m src.backtest simple`, `stats`, `ml` and `heavy`, then `python -m src.champions`, `python -m src.forecast_next` and `python -m src.backtest_full`. The walkthrough is `walkthroughs/03_forecasting.py`.

## The two scores, with examples

Two measures carry every result in this phase.

**Error, called WAPE.** It is the total miss in units as a share of the total units sold.

*Example.* A shop sells 120, 80 and 100 units in three weeks, and the forecast said 100 each week. The misses are 20, 20 and 0, a total of 40. The shop sold 300 in all. The error is 40 divided by 300, which is 13%. In words, the forecast was off by 13 units for every 100 sold. Big sellers count for more than slow sellers, as they do in a stocking plan.

**Lean, called bias.** It says whether the forecast sits above or below what sold, on average. A forecast that is low week after week builds stockouts, and one that is high builds excess stock, so lean is always shown next to error.

*Example.* In the same shop the forecasts add up to 300 and the sales add up to 300, so the lean is zero. The misses cancelled. Now take a second forecaster who says 90 every week in a shop that sells 100 every week. The error is 10% and the lean is 10% low in every single week. The shelf would run short week after week. A method that leans 5% or more in one direction is not allowed to win.

**Accuracy** is the error turned round: 100% minus the error. An error of 20% is 80% accurate. Why the error is WAPE and not the more common MAPE is in the decision log, entry D30. In short, MAPE takes each week's miss as a share of that week's own sales, so a miss of 2 units on a sale of 2 counts as much as a miss of 1,000 on a sale of 1,000, and it has no answer at all for a week with zero sales.

### Why the two scores differ

One item across the account is 80% accurate, and one item in one store is 67%. The difference is chance.

*Example.* Take one item in two stores. Store A is forecast to sell 6 and sells 4, a miss of 2. Store B is forecast to sell 6 and sells 8, a miss of 2. At store level the total miss is 4 on 12 forecast, which is a visible error. Add the two stores together. The forecast is 12 and the sales are 12, so the item level miss is zero. The stores averaged each other out.

A manufacturer plans an item across the whole account, so the item level number is the one that matters for planning. The store level number is for dividing stock between stores.

## Eight findings

**1. A plain average beats last year's week, and the statistical models add nothing to it.**
The simplest ideas won. For one item in one store, repeating last week is off by 43.2% and the same week last year by 46.6%. The average of the last 13 weeks is off by 37.1%, and 36.5% once the calendar is taken into account.

The statistical models land in the same band. Simple smoothing scores 39.1%, Theta 39.9%, and exponential smoothing with a trend (ETS) 41.6%, which also leans 3% high. Croston, built for slow sellers, reaches 36.0% on the whole range.

![Error by method](figures/p3_01_method_ladder.png)

*Why a plain average wins.* How many units of one product one store sells in one week is mostly luck. Picture rolling a die: you cannot predict the next roll from the last one. A single week from last year carries that week's luck into the forecast, on top of this year's. An average of 13 weeks cancels most of it. A better algorithm cannot remove luck. It can only avoid adding its own noise, and a trend model such as ETS chases the noise.

*What the calendar adjustment does.* The model learns from the chain's history that each of the first five days of a month lifts its week by about 3%, and that Christmas week runs about 16% above its neighbours. So a week that holds a payday is forecast a little higher. It gains 0.6 points. Matching same week last year to the pay cycle changed the reference week in only 6% of forecasts and made things slightly worse (47.5% against 46.6%), so it was dropped.

**2. The heavy statistical methods cost a lot and give nothing over an average.**
Time matters when you have 174,595 series to forecast every week. On one computer core, one forecast for 1,000 series takes under a second for averages and Croston, 11 seconds for ETS, 37 for Theta and 430 for ARIMA, which is 39 times ETS.

For a sense of scale, 430 seconds per 1,000 series would take about 21 hours of computer time to cover 174,595 series. On a slice of 300 series ARIMA scored 35.0%, level with the calendar adjusted average at 35.1%. Seasonal Holt Winters needs two full years of history, failed on the later forecast date, and scored 48.7% where it ran.

![Computer time per 1,000 series](figures/p3_07_cost_of_methods.png)

**3. Machine learning cuts the error by 3.5 points, and most of that comes from learning across all series.**
One model learns from every series at once. It uses recent sales, last year's weeks, the store and the product category.

*How it helps.* The model has seen how thousands of similar items behaved after a spike, so it knows a recent jump usually falls back. A simple average treats every item as if it had never met another.

At store level the error falls from 36.5% to 33.0%. At item level, with the stores added up, it falls from 23.5% to 19.9%, which is 15% less error. It was added in three steps. Learning from history alone takes the error to 34.3%. The calendar takes it to 33.4% and the promotion plan to 33.0%. A second library (XGBoost) with the same inputs gives 33.8%, so the finding does not depend on one tool.

![Machine learning in three steps](figures/p3_02_ml_steps.png)

The model leans on the product category, the time of year, the 26 week average, the weeks to Christmas and last year's level around the same weeks. It beats the best simple rule at all eight dates. The gap grows with history: 0.6 and 1.4 points at the first two dates, when it had about a year to learn from, and 3 to 7 points at the later dates. It leans about 3% low on average, and 8% low at the first date, when Christmas was ahead and the history held only one.

**4. Error depends more on the kind of demand than on the method.**
*Example.* A steady item sells 98, 102, 100 and 101 in four weeks. A lumpy item sells 0, 0, 0 and 400. Both average 100, and no formula can tell when the 400 will land.

Steady items, 87% of volume, miss by 29% at store level with machine learning. Variable items miss by 58%, occasional items by 55% and lumpy items by 92%. Machine learning helps most on variable items (58% against 80% for the average) because it learns that a recent spike tends to fall back.

Lumpy items miss by about as much as they sell, and no method changes that. A product that sells in a few big orders a year cannot be forecast one store and one week at a time. It needs a minimum and maximum stocking rule and a forecast at item level.

![Error by kind of demand](figures/p3_05_error_by_kind.png)

**5. Adding up the stores cuts the error from 33% to 20%, and accuracy holds for 12 weeks.**
This is the store example from earlier, at scale. A manufacturer plans an item across the whole account, and the stores average each other out. Store level numbers are for allocating stock to stores. Item level numbers are for planning.

With machine learning the error is 27% in week 1 and 35% in week 12 at store level. The forecast gets worse the further ahead it looks, but slowly. ETS slides from 32% to 48% over the same weeks.

![Error at two planning levels](figures/p3_06_planning_level.png)

![Error by weeks ahead](figures/p3_03_error_by_horizon.png)

**6. Christmas week is the exception.**
Same week last year is the best rule in Christmas week (45% against 56% for the adjusted average and 58% for machine learning) and the worst rule in every other week. Only 2 of the 96 weeks scored are Christmas week, so this is a small sample.

The reason is plausible. The history holds one Christmas, and no model can learn a season from a single example. A student shown one picture of a cat has not learned what a cat looks like. Forecasts that reach into December need a planner's check against last year until two Christmases are in the data.

![Error by type of week](figures/p3_04_week_types.png)

**7. The planning ranges hold, and some items lean one way.**
Each forecast comes with a low and high end built from how far the same kind of forecast missed before.

*Example.* A forecast of 100 might come with a range of 70 to 130. The range is a statement that most outcomes will land in between. It was aimed at 80%.

On three forecast dates the range had not seen, 82% of outcomes landed inside a range aimed at 80%. At item level it was 82.5%. So the ranges can be trusted to mean what they say.

Checked item by item, 120 items (3%) are forecast too low by more than 10% on at least six of the eight dates, and they carry 7% of volume. 90 of the 120 are A items, the top sellers. A further 307 items (9%, with 3% of volume) are forecast too high in the same way, and the other 88% are balanced. Across the whole range the item level error is 21%, in line with the 20% in the test set. The items that lean go on the planner's list in Phase 4.

![Share of outcomes inside the planning range](figures/p3_08_range_coverage.png)

![One typical item, forecast and what happened](figures/p3_09_one_forecast.png)

![Items that lean](figures/p3_10_items_that_lean.png)

**8. The next 12 weeks.**
From the last complete week, 7 August 2017, the range is forecast to sell 68 million units over 12 weeks. That is 6% above the same weeks last year across every item sold then (63.9 million units), and 11% above on the 3,859 items in this forecast (60.9 million units). The 3 million unit gap is items sold last year that are no longer forecast, and the 11% includes new items that had no sales last year. On the same item and store shelves only, last year was 59.5 million units and growth is 14%. The Power BI report uses the 3,859 items. The forecast is 4% below the last 12 weeks for the same series.

The weekly pattern shows the pay cycle: the weeks that hold the 1st of September, October and November run 6% to 14% higher than the weeks around them.

For the same series the machine learning forecast is 5% below the calendar adjusted average. It follows the recent weeks that did not hold a month start, which were weaker than the 13 week average. In backtests the model won at all eight dates and leaned 1% to 3% low, so the plan should use it and use the upper part of the range for items where a stockout costs more than extra stock. One check on the single item chart: for that item the forecast ran 17% above actual sales after a spike in the history, and the range still held every week.

![Forecast for the next 12 weeks](figures/p3_11_next_12_weeks.png)

## Two more scores: scaled error and range sharpness

WAPE counts big sellers more, which fits a stocking plan. It can also hide how a method treats slow sellers. Two other scores answer two questions a careful reader asks (`outputs/profile/forecast_scores_scaled.csv` and `forecast_scores_ranges.csv`).

**Does the champion still win when every series counts equally?** The scaled error (MASE) divides each miss by how much that same series usually moves from one week to the next. *Example.* A series that normally moves by about 3 units a week and is forecast 4 units off scores 1.3. A score of 1 means a miss as large as the usual week to week move, and lower is better. A slow seller gets the same say as a big seller.

![Scaled error by kind of demand](figures/p3_15_scaled_error_by_kind.png)

| Kind of demand | 13 week average with calendar | Machine learning champion | Best of Croston and TSB |
|---|---|---|---|
| Steady | 1.28 | 1.26 | 1.25 |
| Variable | 1.30 | 1.13 | 1.23 |
| Occasional | 2.64 | 3.03 | 2.48 |
| Lumpy | 2.41 | 2.69 | 2.35 |
| All series | 1.43 | 1.43 | 1.41 |

The champion wins on variable series (1.13 against 1.30) and edges the benchmark on steady ones. On occasional and lumpy series the simple methods for slow sellers score better. Those series are 13% of series and about 3% of units, which is why WAPE, which follows units, does not show it. Over all series the champion and the benchmark tie on this score. The conclusion is a refinement and not a reversal: the champion stays the engine for the 97% of units that sit in steady and variable series, and a slow seller method is worth testing for occasional and lumpy series. That change was not made, and a new backtest would be needed before it is.

**Does a better forecast also give a tighter range?** Two scores answer this. The interval score adds the width of the range to a penalty of ten times the distance for every outcome that lands outside it, so a range cannot win by being wide. The quantile loss scores the low end as a forecast of the 10th percentile and the high end as the 90th. Ranges were built the same way around the champion and the benchmark, set on the first five dates and judged on the last three.

![Range sharpness](figures/p3_16_range_sharpness.png)

| Level | Forecast | Held | Width, share of units | Interval score | Quantile loss |
|---|---|---|---|---|---|
| One item in one store | Benchmark | 81% | 148% | 206% | 10.3% |
| One item in one store | Champion | 82% | 137% | 195% | 9.8% |
| One item, stores added up | Benchmark | 82% | 84% | 134% | 6.7% |
| One item, stores added up | Champion | 82% | 68% | 115% | 5.8% |

For the same coverage the champion's range is 8% narrower for one item in one store and 19% narrower for one item across the account, and its interval score is 5% and 14% better. A better forecast gives a tighter range, which means a smaller buffer for the same protection.

## The methods in plain words

Each method here has a long history. Averages are the oldest. Exponential smoothing dates from the 1950s. ARIMA was set out by Box and Jenkins in 1970, and Croston's method for slow sellers by J. D. Croston in 1972. Machine learning here is gradient boosting, a method of building a prediction from many small decision rules, applied by this project through the open source LightGBM library. Each was run on the same test so they can be compared.

Error is for one item in one store, and for one item with the stores added up. Lean is at store level. Time is one core, per 1,000 series.

| Method | What it does | Store error | Item error | Lean | Time | Can a planner explain it |
|---|---|---|---|---|---|---|
| Repeat last week | Next weeks look like this week | 43.2% | 27.4% | none | none | Yes |
| Same week last year | Next weeks look like the same weeks a year ago | 46.6% | 27.9% | 2% low | none | Yes |
| 13 week average | The average of the last 13 weeks | 37.1% | 24.4% | none | none | Yes |
| Average with calendar adjustment | The same, with pay cycle and holidays taken out and put back | 36.5% | 23.5% | none | none | Yes |
| Exponential smoothing with trend (ETS) | A weighted average that also extends a trend | 41.6% | 26.9% | 3% high | 11 s | Mostly |
| Theta | A long term line plus a short term wiggle | 39.9% | 26.1% | none | 37 s | Partly |
| Croston | For slow sellers: how often it sells and how much | 36.0% | 23.6% | 1% low | under 1 s | Partly |
| ARIMA | A statistical model of how weeks relate to earlier weeks | 35.0% on a 300 series slice, the average scored 35.1% | | | 430 s | Partly |
| Machine learning (LightGBM) | One model learned from every series at once | 33.0% | 19.9% | 3% low | about 1 s, with training | Partly |

## Every method tried, with its accuracy

Eighteen methods were scored on the same 2.3 million weeks of the past, and two slow ones on a small slice. Accuracy is 100% minus the error. The machine learning model with the promotion plan is the champion. It is 67.0% accurate for one item in one store and 80.1% accurate for one item across the account, both on the 650 item comparison sample. The full backtest of 4,035 items, used for the accuracy shown in Power BI, scores 78.9% for one item across the account. The benchmark it has to beat, the 13 week average with calendar adjustment, scores 63.5% and 76.5%. A *benchmark* is the simple method a real model must beat to justify its cost.

![Accuracy of all 18 methods](figures/p3_12_method_accuracy.png)

The next table gives both planning levels and the lean of each method. Adding up the stores lifts every method by 12 to 19 points. Croston with a bias fix (SBA) scores slightly better than Croston (64.4% against 64.0%) and leans 6% low, which breaks the 5% limit, so it cannot be champion.

![All 18 methods, both planning levels](figures/p3_13_method_table.png)

ARIMA and seasonal Holt Winters are too slow for the full test, so they were scored on 300 shelves at the last two dates, next to the other methods on the same weeks. ARIMA ties a plain average and takes 430 seconds per 1,000 shelves. Holt Winters produced a forecast for only half of the weeks.

![ARIMA and Holt Winters on a slice](figures/p3_14_slow_methods.png)

In production the champion forecasts every shelf with 26 weeks of history or more. The 8,726 newer shelves get a flat average of their recent weeks, marked low confidence. The scores are in `outputs/profile/method_scoreboard.csv` and `slow_methods_slice.csv`, and `python -m src.metric_check` reproduces them.

## What we gain and give up with machine learning

* **Accuracy.** It removes 10% of the store level error and 15% of the item level error against the best simple rule, at every forecast date and every horizon. Compared with repeating last week it removes 24%.
* **Explanation.** A planner can explain an average in one sentence. The model has no single rule. It can say what it leans on (category, time of year, recent level), and its forecast comes with a range. A planner who has to defend a number to a customer will find that a harder conversation.
* **Maintenance.** It must be retrained each planning cycle and its lean tracked. The simple average needs nothing.
* **Data needs.** It needs the promotion plan and a clean history. The promotion plan added 0.4 points overall, mostly in the first two weeks.
* **Where it fails.** Christmas, with a single Christmas in the data. New items with no history. A lean of about 3% low.
* **Cost.** It is cheap to run: training on a sample and forecasting take about a second per 1,000 series on one core.

The recommendation is to run the machine learning forecast as the engine, and to keep the calendar adjusted 13 week average as the benchmark it must beat in every cycle. If the model stops beating the benchmark, the planners fall back to it. Forecast value added, measured against that benchmark, is tracked in Phase 4.

## Questions for the business

* How far ahead is the promotion calendar locked at the account? The project assumed two weeks, the length of the plan in the data. A longer lock would help the model more.
* Is the planning level the item across the account, or each store? The answer sets how much of the store level error matters.
* Are there records of earlier Christmases, before 2015, that can be added once the missing item data is explained? A second Christmas would change the table above.

## Limits

* The history used is the clean window from June 2015. It holds one full Christmas and at most two years.
* The test set is 650 items, and the champion was chosen on the same eight dates it is scored on. The planning ranges were set on the first five dates and judged on the last three, but some outcomes from the early dates were not yet known when the judged dates began. A strict repeat that used only outcomes known on each date held 82.0% at store level and 81.6% at item level against the 80% target, and a champion chosen from known outcomes only scored 31.6% error against 31.5%, so the method comparison carries only a small optimism (`docs/limitations_register.md`, row 8).
* Series with long outages, or with under 52 weeks of history, are not in the backtest. Series with 4 to 25 weeks of history get a flat recent average and are flagged low confidence.
* A spike in raw sales has almost no effect on any result. Only 22 of 2.3 million scored weeks differ between capped and raw sales, and every accuracy figure moves by 0.03 points or less.
* The forecast for the next 12 weeks covers 97.8% of recent volume. The rest sits in series with too little history.
* No prices or costs are assumed anywhere. Errors are in units.
* The champion was chosen on WAPE. On scaled error it does not beat the slow seller methods for occasional and lumpy series (13% of series, about 3% of units). That is noted above and the method for those series was not changed.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| The weekly history from Phase 1 | The 12 week forecast with low and high ends (`data/processed/forecast_next12.parquet`, and `outputs/forecast_item_next12.csv` by item) | Phase 4 splits it. Phase 5 turns it into stock. Phase 6 compares it with recent sales |
| The item labels from Phase 2, used to choose methods | The backtest of 8 past dates (`data/processed/backtest/`) | Phases 4 and 5 read how wrong the forecast was in each kind of week |
| | The list of items that lean (`outputs/item_forecast_accuracy.csv`) | Phase 4 puts them in the planner queue |
| | The benchmark, the 13 week average with calendar adjustment | Phase 4 tracks forecast value added against it |

## What goes to the next phases

* **Phase 4, promotions.** The forecast carries the plan for the first two weeks. Phase 4 separates the baseline from the promotion lift, and tracks forecast value added against the benchmark.
* **Phase 5, inventory.** The planning ranges become safety stock. A 15% lower item level error means a smaller buffer for the same service level, which Phase 5 will put a number on with simulated lead times.
* **Items that lean** go onto the exception list for planners.
