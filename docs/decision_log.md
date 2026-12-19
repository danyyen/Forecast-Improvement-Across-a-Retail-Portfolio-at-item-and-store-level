# Decision log

Every rule that changes a number lives here with the reason for it, the alternative I turned down, and what it costs. If a rule turns out to be wrong, the entry says where to change it.

Constants referenced below are in `src/config.py` and at the top of `src/build_weekly.py`.

## Phase 1: data preparation

### D1. DuckDB and Parquet for the heavy work, pandas for the small work

The sales file has 125 million rows and takes 4.7 GB as CSV. Loading it into pandas needs more memory than a laptop should spend, and every question reads the whole file again. I convert once to Parquet (347 MB) and run aggregations in DuckDB, which streams from disk. Pandas takes over when the data is down to weekly series for a chosen scope.

Cost: SQL and Python mix in the pipeline. The gain is that a full rebuild takes about 90 seconds.

### D2. Planning week runs Monday to Sunday, partial weeks are dropped

The feed starts on a Tuesday and ends on a Tuesday. A half week looks like a sales crash, so the first week (starting 7 January 2013) and the last full week (starting 7 August 2017) bound the history. The forecast origin for every later phase is the week starting 7 August 2017.

Cost: two days of the newest data (14 and 15 August) are set aside. They stay available as an early signal for the first forecast week in Phase 3.

### D3. Zeros are filled only inside an item's life at a store

The feed has no row when nothing sells. A week without a row is a zero only if the item was already selling at that store and was still on the range. I fill from the first week with a sale to the last, and to the end of the history when the item sold in the last 8 weeks. After the last sale of an item that has gone quiet, no zeros are added.

Alternative turned down: fill every store and item combination for every week. That would create 52 million rows, nearly double the 27 million kept, and teach the models that items "sell zero" for years before they existed.

Cost: an item that is delisted and relisted looks continuous. A genuinely slow mover (one sale every 10 weeks) can look dormant. The cut off is `DORMANT_AFTER_WEEKS = 8`.

### D4. A dark store week is unknown, not zero

A store with no rows on a day was closed or not reporting. The transactions file is also empty on those days, so there is no second source. A store week is usable only if the store reported on every day the network traded. Network closure days (25 December, 1 January) are read from the data: fewer than half of the live stores report. That found exactly eight days in four years.

Result: 71 store weeks out of 12,014 are excluded, 0.09% of units. Six stores are affected for 3 to 15 weeks, and eight stores have a partial opening week.

Cost: I cannot say whether a dark period was a renovation, a closure or a reporting fault. The answer matters for the baseline after reopening, and is listed as a question for the business.

### D5. A feed gap is unknown, not zero

This is the largest finding in the data. About 730 established items disappear from every store at once on four occasions (40 weeks in total, before June 2015). In a normal week 1.5% to 4.5% of regularly sold items are absent. In those weeks it is 23% to 28%.

Rule, in plain words:

1. An item is "regularly sold" if it normally sells in at least 8 stores in a week, over at least 30 weeks.
2. It is "absent" in a week when it sells in fewer than 30% of its usual number of stores.
3. A week where more than 10% of regularly sold items are absent is a feed gap.
4. An item is blanked only if its absence began within 2 weeks of a gap starting. It stays blanked until it returns, plus one week either side, because the weeks where coverage switches on or off are only partly reported.

Why step 4 matters: an item that was already absent for its own reasons, such as a seasonal good, keeps its zeros. A first version of the rule blanked those too, which hid genuine zeros. A test covers it.

Alternatives turned down: blanking every absent item in a gap week (too broad), and filling gap weeks by interpolation (invents data for a quarter of the range).

Cost: 0.72% of units sit in blanked weeks. The clean window for the full range starts in June 2015, which leaves 114 weeks. Seasonal models for the affected items have two yearly cycles at most.

### D6. Returns are kept apart from demand

There are 7,795 return lines in 125 million, about 143,000 units. Demand is gross sales (negative lines floored at zero) and returns sit in their own column. Netting them would make a week with a return look like lower demand.

### D7. One off spikes are capped, with the original kept

A week is capped when it is above 500 units and more than 20 times the larger of two reference levels: the item's own usual busy week at that store (95th percentile of selling weeks, with the single biggest week left out so a spike cannot lift its own benchmark), and the busiest of the four weeks either side. It is replaced by that reference level.

Calibration on the full history, with a 500 unit floor throughout:

| Multiple | Weeks capped | Share of units | Note |
|---|---|---|---|
| 10 | 584 | 0.11% | Catches many fast building December items |
| 15 | 394 | 0.08% | |
| 20 | 273 | 0.07% | Chosen. Cuts bulk orders and keying errors |
| 30 | 166 | 0.05% | Leaves obvious bulk orders in |

A first version that compared each week only with the item's yearly level cut 120 to 140 weeks every December, mostly seasonal goods that build over a few weeks. Adding the neighbouring weeks as a second reference fixed most of that. Looser multiples still caught December items I could not tell apart from real peaks, so I stayed conservative. These counts were taken before I left the biggest week out of each item's benchmark, as described above. The final rule caps 283 store item weeks, 0.068% of units.

The largest cut is 45,202 units in one week at store 20 in the week of 18 April 2016, in the days after the earthquake.

Limits, stated plainly:

* The history is scrubbed once, after the fact, using the whole series. In a live process the same scrub is done each month with the data available. The effect on forecast accuracy is tested in Phase 3 by running the backtests on raw and capped history.
* Items with fewer than 26 selling weeks are not scrubbed, because the benchmark would be unreliable. The largest single line in the file (89,440 units at store 39, October 2016) belongs to such an item and is untouched. It is dormant and outside every later scope.
* Spikes at stores 35 and 26 recur in December every year. They are capped in the statistical baseline and should be handled as planned customer orders.

### D8. Promotion data starts in April 2014

The flag is blank on every line before April 2014 and fully populated after. Blank means not recorded, so promotion analysis, uplift and every model feature built from promotions use April 2014 onward. The first full tracked week is the week starting 7 April 2014.

### D9. How I compare years and measure seasonality

Comparing 2013 with later years is unsafe: the range steps up in three waves (D5) and a first sale date cannot be read as a launch date. Growth is compared over the last two clean years (12 months to August 2016 against 12 months to August 2017). Stores that were dark are scaled for the share of weeks they reported.

Seasonal profiles use a fixed set of store and item pairs with an unbroken run of usable weeks, so the product mix cannot change from week to week. A three year set (2014 to 2016, 156 weeks) serves the weekly pattern. A two year set (June 2015 to May 2017, 104 weeks) serves categories and regions and includes produce. The weeks after the April 2016 earthquake are left out of category and regional profiles.

### D10. Honest labelling of what is observed and what is simulated

The data has no inventory, no supplier lead times, no costs and no prices. Phase 5 simulated lead times, starting stock and supplier reliability. Every simulated input carries a `sim_` prefix in its column or file name, lives in its own table, and is listed in `outputs/inventory/sim_assumptions.csv` with the assumption behind it. Observed and simulated data are never mixed in one table.

### D11. Whose seat we sit in: a CPG manufacturer with this chain as a key account

The data is one retailer's point of sale. A manufacturer sees the same file as customer sell out for a key account. Sell out is not the manufacturer's own demand signal. Shipments to the retailer (sell in) follow sell out, the retailer's stock and the promotion plan agreed with the account.

What that changes:

* Forecasts in Phases 3 and 4 are sell out by store and item, the signal a manufacturer reads to anticipate orders.
* Promotions are read as trade promotions agreed with the account. That fits the 16 day promotion visibility in the test file.
* Phase 5 converts the forecast into the quantity to ship to the retailer's warehouse. The retailer's stock position, the manufacturer's lead time and the supplier fill rate are simulated and carry a `sim_` prefix.
* Service targets are written as case fill rate and on time in full. Perishables carry a shelf life, so over supply turns into waste.

Simplification stated openly: the range spans many suppliers. I treat the whole range as one manufacturer's portfolio sold through this account. Production capacity and other customers are not in the data, so Phase 6 uses labelled assumptions for them.

## Phase 2: segmentation

### D12. Two views: the item for the planner, the series for the engine

A planner owns an item across the whole account and cannot own 150,000 store series. Importance, variability, seasonality, promotion exposure and lifecycle are therefore measured per item and drive the planning treatment. The forecasting engine works on store and item series, so each series gets its own demand pattern, which picks the family of methods to test.

Cost: the two views can disagree. An A item can contain small series in small stores. That is intended, because those series are forecast automatically and the planner reviews the item.

### D13. ABC on units, annual run rate, 80 / 15 / 5

Items are ranked on units per week over the weeks they were selling in the last 52, scaled to a year, so a recently launched item is not penalised for the weeks before it existed. A reaches 80% of units, B the next 15%, C the rest. The item that crosses a threshold takes the higher class, so A always reaches 80%.

Why units: the data holds no prices or margins, and I do not assume any. A manufacturer would rank by revenue or margin, and the A list would change. The ranking stays on units and is stated as a limit. It can be rerun when a price or margin per item exists.

### D14. Variability and demand pattern use the standard cut offs

XYZ uses the coefficient of variation of weekly units, X up to 0.5, Y up to 1.0, Z above. Demand pattern uses the Syntetos and Boylan cut offs, 1.32 weeks between sales and a squared variation of 0.49 in sale sizes, giving steady, variable, occasional and lumpy.

I kept the conventional values and did not tune them to the data, so the classes mean the same to any planner. The result is a calmer range than the textbook: 72% of series are steady and more than 80% of A items are X. At item level demand is smoother than at store level, because stores average out. A series needs 26 weeks of sales in the last year to be classified.

### D15. Seasonality: the monthly shape has to repeat, and has to be big

A weekly decomposition (STL) was tried first. With about two years of clean data it fits almost any pattern, and it called 99% of items seasonal. It also took seven minutes. I dropped it.

The measure kept asks a practical question. Take each item's average demand per store by month for each of the last two yearly cycles (June 2015 to May 2016, June 2016 to May 2017), with the earthquake weeks left out. Seasonal strength has two parts: the size of the monthly swing (standard deviation of the monthly index) and how closely the two years agree (correlation of the two monthly shapes). Strong is a correlation of 0.7 or more and a swing of 0.15 or more. Some is 0.5 and 0.08. A spike in one year only has no correlation with the next and scores as not seasonal.

Cost: an item needs nearly every week of the two cycles. 1,047 items (26%) are not judged, because they are recent or sit among the items missing from the data before mid 2015. They are treated as non seasonal until two clean years exist. The measure finds strong repeating seasons and cannot separate a mild season from noise.

### D16. Promotion exposure and style

Exposure is the share of selling days flagged as on promotion over the last 52 weeks. None is zero, light is under 10%, moderate is under 30%, heavy is 30% or more. Style looks at runs of consecutive flagged days. A series is sustained when most of its promoted days sit in runs of 7 days or more, and otherwise it runs short deals.

Why: the flag shows two mechanics. Many promotions are runs of several weeks, and about a quarter of promoted days are isolated single days, concentrated on Wednesdays and Fridays. Phase 4 needs to treat them as separate events.

A raw comparison of promoted and unpromoted weeks (1.9 times for four or more promoted days, 1.4 times for one to three) is shown as a first look only. It is not an uplift estimate, because promotions are scheduled into busy periods and onto items that already sell well.

### D17. Planning treatments, first matching rule wins

1. No store still sells the item: Retire review.
2. Under 26 weeks on the range: New item watch.
3. An A item that is not X, or heavily promoted, or strongly seasonal: Planner owned.
4. Any other A or B item: Automated, exceptions reviewed.
5. Everything else: Fully automated.

Result: 393 items (10%) are planner owned and carry 19% of volume.

Choices and costs:

* B items never become planner owned, however variable. They carry little volume each, and the exception queue in Phase 3 will still surface them when they go wrong.
* Perishables are not a separate treatment in this phase. 78 of the 393 planner owned items are perishable. Phase 5 brings shelf life and waste into stocking decisions.
* Treatments are a snapshot at 7 August 2017 and should be refreshed every planning cycle.

### D18. A new item is under 26 weeks on the range

Half a year is the shortest span in which a level can be estimated and a trend guessed, and it is shorter than any seasonal cycle. At item level the clock starts at the first sale anywhere in the chain. At series level it starts at the first sale in that store, so an existing item opening in a new store is treated as new there and borrows the shape of the same item in similar stores.

## Phase 3: forecasting

### D19. How the backtest is built

Eight forecast dates, four weeks apart, from 31 October 2016 to 15 May 2017. At each date a method sees only the history up to that week, forecasts the next 12 weeks, and is scored on the weeks that followed. The dates cover Christmas, paydays and ordinary months.

A series is included on a date when a planner would really have forecast it: at least 52 weeks of history, nearly every week observed, no long hole, and a sale in the last 8 weeks. Eligibility is judged only on data up to that date, so a series that stops selling later is still included. Choosing series that were alive at the end of the history would flatter every method.

The evaluation set is 650 whole items drawn by importance class (300 A, 200 B, 150 C), with every store that sells them: 25,426 series. Whole items let accuracy be measured at store level and at item level. Results are weighted back to the full range.

Cost: 650 items cannot answer "which items are consistently under forecast". A separate run (`python -m src.backtest_full`) backtests the champion methods on every item for that question.

### D20. Accuracy is measured with WAPE and bias, volume weighted

WAPE is the total miss in units divided by the total units sold. Bias is the total forecast minus the total actual, as a share of actual. Both are volume weighted, so one big seller counts for more than one slow seller, the way it does in a stocking plan. A forecast can have a good WAPE and still lean the same way every week, which is how stockouts and overstock build up, so bias is always reported next to WAPE.

Segments for reporting (steady, variable, occasional, lumpy) are recomputed at each forecast date from the 52 weeks before it. Using the Phase 2 labels, which look at the latest year, would let the future in.

### D21. Simple rules first, and a complicated method must beat a simple one by more than a point

Order of the ladder: repeat last week, 4 and 13 week averages, same week last year, same week last year matched to the pay cycle, a 13 week average with calendar adjustment, then exponential smoothing (SES, ETS), Theta, and the Croston family for slow sellers, and only then machine learning.

The champion for each kind of demand is the simplest method within one point of WAPE of the most accurate, and a method that leans 5% or more in one direction does not qualify. Every extra bit of complexity has a running cost: more to maintain, harder to explain to a planner who has to defend a number, and more that can break.

Cost: the one point tolerance and the 5% bias limit are conventions. They are written down here, and the result is shown for any other setting by changing two numbers in `choose_champions`.

### D22. The calendar adjustment is learned from the chain, and read as percentages

The weekly chain total is compared with the average of the 13 weeks before it, and that ratio is explained by the calendar: the first five days of a month, the last two, closure days, holidays, events and Christmas week. Each coefficient reads as a percentage per day or per week, for example each of the first five days of a month lifts its week by about 3%, and Christmas week runs about 16% above its neighbours. The adjustment takes the calendar out of the last 13 weeks before averaging and puts it back for the weeks ahead. Only weeks up to the forecast date are used.

### D23. The pay cycle match of same week last year was tested and dropped

Phase 1 noted that the week that holds the 1st of the month moves by a day or two each year. The matched version of same week last year picks last year's week, or the one either side, whichever lines up on pay cycle, Christmas and closure days. It chose a different week for only 6% of forecasts and was slightly worse than the plain version. A 52 week gap is one day off the calendar, and the noise in a single store week is far larger than the pay cycle shift. It stays in the results as a negative result and out of every champion.

### D24. Machine learning: one global model, scaled target, squared error

One model is trained on all series together. Each row is a series at a forecast date and a horizon. The target is demand as a multiple of the series' own recent level (the 13 week average), and each row is weighted by that level, so the loss is the miss in units and series of very different sizes can share one model.

Inputs, added in three steps so the source of any gain can be seen. History: the last four weeks, recent averages, last year's weeks, spread and zero share, store and category descriptors. Calendar: paydays, holidays, events, Christmas and closure days, store level holidays. Promotions: the promotion plan, known two weeks ahead and left empty beyond that.

Algorithm and settings. The method is gradient boosted decision trees, fitted with LightGBM 4.6.0 as a regression with squared error. The settings are fixed in `fit_gbm` in `src/forecast_models.py`: 250 trees, a learning rate of 0.06, up to 63 leaves a tree, at least 100 rows in a leaf, each tree sees 80% of the rows and 80% of the inputs, a ridge penalty of 1.0, 127 bins per input, and a fixed random seed. The shelf's category and the store type are given as categories. The XGBoost cross check uses 250 trees, a depth of 8, a learning rate of 0.06, a minimum weight of 100 in a leaf and the same 80% sampling. Rows are every shelf at every fourth forecast date, for 1, 2, 3, 4, 6, 8, 10 and 12 weeks ahead. The backtest refits the model at each of the eight dates on a random 12,000 shelves and scores every eligible shelf. The production forecast trains on a random 40,000 shelves. The champion has 36 inputs: 18 from history, 4 about the shelf, 11 from the calendar and 3 from the promotion plan. There is no automated tuning search, so tuning the settings is an open option. No neural network or deep learning method was tried.

Rules that keep it honest: training rows exist only when the forecast week is no later than the last week the model may know; the earthquake weeks are not training targets; and a test scrambles every sales value and promotion flag after the forecast date and checks that no input changes. That test was proved by planting a deliberate leak and watching it fail.

### D25. Objective: squared error, after absolute error was rejected

Absolute error (aiming at the typical week) was the first choice because it matches WAPE. It was five times slower to train, and it made the forecast lean 15% low, because for sales data the typical week sits well below the average week. A forecast that leans 15% low builds stockouts. Squared error aims at the average week and leaned far less.

Poisson and Tweedie objectives, built for counts, were compared with squared error on two validation dates (4 July and 1 August 2016) whose forecast weeks end before any scored week. They were within 0.3 points of each other and none leaned less than squared error, so the simplest objective stays. XGBoost with the same settings is run as a cross check.

### D26. ARIMA and seasonal Holt Winters are timed on a small slice, not run on the full sample

Measured on one core, ARIMA took about 430 seconds per 1,000 series, 39 times slower than exponential smoothing (11 seconds) and thousands of times slower than an average. Across 140,000 series for 8 forecast dates that is days of computing, so both were scored on a slice of 300 series at the last two forecast dates.

On that slice ARIMA scored 35.0%, clearly better than ETS (39.5%) and level with the calendar adjusted 13 week average (35.1%). Machine learning scored 31.2% on the same series. So ARIMA earns nothing over a plain average here and costs far more to run.

Seasonal Holt Winters needs two full years of history. It produced a forecast for only half of the series and dates, failed outright on the later date, and scored 48.7% where it ran. With a clean window that starts in June 2015, seasonal methods become available only for the most recent forecast dates, which is a reason to use methods that learn the season across all series at once.

Cost: the slice is small (7,158 scored weeks), so the ARIMA result carries more uncertainty than the full sample results.

### D27. Planning ranges come from past misses, by kind of demand and distance ahead

For each kind of demand and each stretch of the horizon (weeks 1 to 4, 5 to 8, 9 to 12), the misses of the champion forecast are measured in units relative to the series' recent level. The 10th and 90th percentile set the low and high end. About 8 outcomes in 10 should land inside. The range is set on the first five forecast dates and judged on the last three, which it has not seen. Item level ranges are calibrated separately on item level misses, because store ranges do not add up.

### D28. History used for forecasting starts in June 2015

Older history exists for most items, but it is patchy for the quarter of the range that went missing from the sales data. Using the clean window for everything keeps the comparison fair and means every series, old or new, is judged on the same footing. Cost: seasonal methods see at most two years. Starting earlier for the items with clean older history could help them, and is a follow up.

### D29. Series with under 26 weeks of history get a flat recent average, flagged low confidence

There is no way to estimate a level and a trend from a few weeks, so the forecast is the average of the weeks that exist (at least 4), with a wide planning range borrowed from the lumpiest segment. Series with under 4 weeks get no forecast. They carry 2% of volume.

### D30. Error is WAPE, and MAPE is shown only to explain why

MAPE takes each week's miss as a share of that week's own sales, then averages the percentages, so every week counts the same. WAPE adds all the misses and divides by all the sales, so a big week counts for more. For a stocking plan, units are what matter, so WAPE is the headline.

The evidence comes from the Phase 3 backtest, 2.3 million scored weeks, and is reproduced by `python -m src.metric_check`.

* **MAPE has no answer for a week with zero sales.** 5.9% of the tested weeks are zero. That is 3% of steady weeks, 25% of occasional weeks and 31% of lumpy weeks. Those are the weeks where an over forecast leaves stock on the shelf, and MAPE leaves them out.
* **MAPE gives a slow week the same vote as a fast one.** Selling 2 against a forecast of 4 is a 100% miss and counts as much as a 100% miss on a week of 1,000. A handful of very slow weeks can swing the average.
* **MAPE rewards a low forecast.** Cutting the model's forecast by 20% improves MAPE from 65.4% to 55.4%. WAPE worsens from 33.0% to 36.8% and the lean goes to 22% low. A target set on MAPE invites planners to shave their numbers, and shaved numbers build stockouts.
* **MAPE can change the verdict.** On occasional demand the benchmark leans 11% low, so MAPE rates it better than the model (74.3% against 88.0%) while WAPE calls it a tie (55.5% against 55.3%). On lumpy demand MAPE says the model and the benchmark are level (131.8% against 132.0%) while WAPE shows the model removing 24 points (91.9% against 115.9%).

What did not change: across the whole range MAPE and WAPE rank the eight methods in the same order, so the champion would have been the same. WAPE guards against a bad incentive and a blind spot. It did not alter the model choice here.

When each is used. WAPE is the headline for planning at any level above a single product, where volume matters. MAPE is acceptable only where demand sits well above zero and every item should count equally, for example one steady item rated alone, and never without the bias beside it.

Forecast accuracy is quoted as 100% minus WAPE.

| Level | Accuracy of the model | Accuracy of the benchmark |
|---|---|---|
| One item across the account | 80.1% | 76.5% |
| One item in one store | 67.0% | 63.5% |
| One item in one store, steady | 71.1% | 69.4% |
| One item in one store, variable | 41.6% | 20.4% |
| One item in one store, occasional | 44.7% | 44.5% |
| One item in one store, lumpy | 8.1% | 0% |

By weeks ahead, one item across the account runs from 85.8% in week 1 to 79.0% in week 12, and one item in one store from 73.0% to 65.1%. The benchmark is the 13 week average with a calendar adjustment.

Costs. WAPE can pass 100% on lumpy series, which turns accuracy to zero, so accuracy there carries little information. It is volume weighted, so the biggest items drive the headline, and a planner who wants fairness across products reads it by segment. There is no universal good number. The useful comparison is the benchmark a planner can beat, and the next phase tracks that as forecast value added.

## Phase 4: promotions

### D31. Uplift is measured with a shelf level regression, checked against before and after

Three options were put on the table.

* **Shelf level regression, with a before and after check.** Chosen. Sales in each week are explained by the shelf's own level, by what every shelf did in that week, and by whether the week was promoted. That handles promotions placed in busy weeks, uses every shelf with enough promotions, and can show a dip around a promotion. A before and after comparison for each promotion sits beside it, so a planner can audit single promotions.
* **Before and after for each promotion only.** Easy to explain, but noisy. The first week of a promotion is often a part week, only about 25,000 promotion starts qualify, and a few huge weeks pull the average far above the median.
* **Model counterfactual only.** Use the Phase 3 model without promotion inputs as the baseline. It links to the forecast, but the model learned from past promoted weeks, so its baseline can already be partly lifted and would understate the uplift. It is kept for step 3, where the forecast is split into baseline and promotion effect.

The choice matters. In a read only trial on 23,000 shelves, three reasonable methods gave about +52% (before and after, median), +101% (regression) and +124% (regression with the dip terms) for a heavy promoted week. Showing the regression next to the before and after check makes that spread visible instead of hiding it.

### D32. A promoted week is light (1 to 3 days) or heavy (4 to 7 days)

This matches the Phase 2 classes. About 17% of shelf weeks are light and 4% are heavy. The alternatives were a curve by each number of days (richer, but the 6 and 7 day groups are small in many categories and the chart is busier) and a single flag for any promoted day (it mixes a one day offer with a full week deal). A promoted day is a day with a sale that carries the promotion flag, because the data has no row on a day with no sale.

### D33. Defaults inside the uplift measurement

These were set without asking, because they are small, and can be challenged.

* **Shelves.** Established (26 weeks or more), at least 80 usable weeks of the 114 in the clean window, at least 20 normal weeks with no promoted day, and an average of at least 3 units a week. Below that, a log scale mostly measures noise. The earthquake weeks are left out. Cost: slow selling occasional and lumpy shelves are outside the uplift sample, so the result describes the steady and variable shelves that carry most of the volume. D34 narrows the headline further.
* **Scale.** The regression uses log of one plus units, so an effect reads as a percent. It describes a typical shelf, not the volume weighted average. Extra units are worked out from the fitted effects.
* **The dip.** Two extra terms mark the week before a heavy promotion starts and the week after one ends, to catch buying that moves into or out of the promotion.
* **Errors.** Clustered by shelf, shown as a 95% range.
* **Before and after.** The baseline is the average of the 4 most recent normal weeks within the 8 weeks before the promotion, and all four must exist. A baseline under 0.5 units is raised to 0.5.
* **Groups.** All shelves, the four selling frequency bands of D34, and then on daily sellers the 14 biggest categories, steady and variable shelves, and sustained runs against short deals. A group with under 1,000 light or heavy shelf weeks is not reported.

### D34. The headline lift is read on daily sellers, with slower shelves beside it

The first full run gave +102% for a heavy promoted week across all 100,579 shelves, with a 16% dip in the week after. A check by how often a shelf sells showed that figure mixes two kinds of shelf. A daily seller is a shelf that sells on 6 or 7 days in at least 85% of its usable weeks.

| Shelf sells on 6 or 7 days in | Shelves | Share of units | Heavy week | Light week | Week after |
|---|---|---|---|---|---|
| Under 30% of weeks | 31,108 | 7.2% | +200% | +113% | down 15% |
| 30 to 60% | 21,308 | 10.5% | +140% | +121% | down 21% |
| 60 to 85% | 20,180 | 18.2% | +98% | +61% | down 9% |
| 85% or more (daily sellers) | 27,983 | 64.1% | +57% | +15% | up 5% |

Three options were put on the table.

* **Four bands, with the headline on daily sellers.** Chosen. Daily sellers hold 64% of the units and give the cleanest read of demand. The slower bands stay in the report and the charts, labelled as lifts that include whether the shelf was stocked and displayed. Step 3 can give each series a lift that matches how often it sells.
* **Daily sellers only.** One clean set of numbers, but 72% of shelves and 36% of units would have no lift at all.
* **All shelves, one number.** The simplest chart. A planner who applied +102% to a daily seller would roughly double what the data supports.

Why the bands differ. A shelf that sells on a few days a week is also moved by whether it is on the shelf, so its sales lift carries availability. The dip after a promotion appears only on those shelves and fits stock running down. The data holds no stock levels, so the split cannot be proved. Phase 5 is where stock and days of cover enter.

Evidence that the daily seller number holds. On daily sellers the regression gives +48% for the first week of a heavy run and the before and after check gives +43% on average (+33% for the typical single promotion, with 22% of promotions showing no lift). Later weeks of a run lift +61%, which fits a promotion that starts part way through a week having fewer promoted days in its first week. Among daily sellers a promotion adds about 4.7% to the units of those shelves, net of the week before and after.

Results by group on daily sellers. Heavy week lift by category runs from +37% (bread and bakery) and +38% (frozen foods) up to +64% (home care) and +71% (personal care). Steady shelves lift +44% and variable shelves +126%, so the kind of demand matters as much as the category. Sustained runs lift +59% and short deals +44%.

Cost and limit. Produce (2 daily sellers out of 2,170 shelves), deli (5 of 1,448), home and kitchen I (0 of 1,033) and several small categories have almost no daily sellers, so they have no clean read. The earlier +957% for produce is not used anywhere. Promotion return on spend stays out of scope, because the project holds no prices or costs.

### D35. The next two weeks are split with the model counterfactual, checked three ways

Three options were put on the table.

* **Model counterfactual, cross checked.** Chosen. The champion is run twice for the weeks the plan covers, once with the agreed promotions and once with every promoted day removed. The first run reproduces the production forecast and the second is the baseline. The difference is the promotion effect, so baseline plus promotion effect adds up to the forecast exactly. The cross check compares the lift the model implies with the regression of D34 and with each series' own normal level.
* **Regression lift by selling band.** Baseline is the forecast divided by one plus the band's lift. Easy to explain, but it applies one typical lift to every shelf and ignores that the forecast already reacts to the plan.
* **Model counterfactual alone.** Quickest, but nothing would tell a reader whether the promotion effect is believable.

Scope. The forecast sees promotions agreed two weeks ahead and nothing beyond. So only the weeks starting 14 and 21 August 2017 are split. Weeks 3 to 12 carry no known promotion and are read as one number, promotions not yet known. The split covers the 139,951 series with a full forecast, which is 93% of the forecast units in both weeks. The rest are new items on a flat average, and they have no split.

The split adds up. The run with the plan matches the stored production forecast for all 279,902 series weeks, within 0.0002 units.

What it says. Promotions add 327,199 units in the week of 14 August (6.5% of the forecast) and 350,460 in the week of 21 August (6.9%). In week 1, 24,655 series are on a light promotion and 7,244 on a heavy one. Of 3,776 items, 1,973 have a promotion. Grocery I (172,000 units) and produce (155,000) hold 48% of the promotion volume, and the 100 biggest items hold 39%.

The check. For a heavy promoted week on daily sellers the model implies +55%, the series' own normal level gives +54% and the regression gives +57%. 90% of 3,781 series weeks sit within half to double the regression lift. For light weeks the three give +19%, +15% and +15%. A promotion already running at the forecast date could leave the promoted level inside the model's baseline, and 77% of promoted series weeks are of that kind. On daily sellers it does not distort the result: for heavy weeks the model gives +47% against +47% from the normal level on running promotions, and +63% against +59% on new ones.

Where it does not hold. On slower shelves the three measures spread apart. For a heavy week the model gives +58% to +61%, the normal level +67% to +92% and the regression +98% to +200%. The forecast carries the lowest of the three. D34 explains why the regression is high there, because stocking moves those shelves too, so the model's figure is the cautious one, and nothing here shows it is wrong. Only daily sellers are flagged against the regression for that reason.

Short list for a planner. 1,417 daily seller series weeks sit outside half to double the regression lift, sorted by unit gap: 391 heavy (355 above, 36 below) and 1,026 light (467 above, 559 below). Light weeks make up most of the list because a typical lift of 15% leaves a narrow range. The list feeds the planner queue in step 5.

Limits. 17 series weeks have a baseline of exactly zero, which holds 0.3% of the promotion units, and 79 series weeks show a negative effect. Series outside the regression sample, 55% of promoted series weeks and 41% of promotion units, are not checked. Produce is flagged promoted most of the time, so its split has no clean read to compare with.

### D36. Forecast value added is read on five layers, with promoted and normal weeks apart

Three options were put on the table.

* **Five layers, promoted and normal weeks apart.** Chosen. The ladder is repeat last week, the 13 week average with calendar adjustment (the benchmark), machine learning on history, with the calendar, and with the promotion plan. Each layer's gain is the drop in WAPE over the one before. Promoted weeks are read at weeks 1 and 2, where the plan is known, and split by how often a shelf sells.
* **Five layers, all weeks together.** One number per layer. The promotion plan only changes weeks 1 and 2, so its gain is diluted across 12 weeks.
* **Three layers only.** The easiest story, but it cannot say what the calendar or the plan adds.

Accuracy (100% minus WAPE) for one item in one store, from the Phase 3 backtest of 8 forecast dates and 25,426 series:

| Reading | Share of units | Repeat last week | Benchmark | ML history | ML calendar | ML plan |
|---|---|---|---|---|---|---|
| All weeks | 100% | 56.8% | 63.5% | 65.7% | 66.6% | 67.0% |
| Weeks 1 and 2, promoted | 7.3% | 65.5% | 69.0% | 71.2% | 71.6% | 73.1% |
| Weeks 1 and 2, heavy promoted | 2.1% | 55.5% | 52.2% | 56.1% | 56.8% | 61.9% |
| Weeks 1 and 2, light promoted | 5.2% | 69.5% | 75.9% | 77.3% | 77.6% | 77.6% |
| Weeks 1 and 2, normal | 10.1% | 62.6% | 65.5% | 68.9% | 69.7% | 70.8% |
| Weeks 3 to 12, promoted | 34.3% | 60.2% | 66.2% | 67.5% | 67.4% | 67.3% |
| Weeks 3 to 12, normal | 48.4% | 51.8% | 60.2% | 63.1% | 64.6% | 65.1% |

For one item across the account the same five layers read 72.6%, 76.5%, 78.4%, 79.6% and 80.1%. The all weeks row matches the Phase 3 scoreboard.

What it says. Over all weeks the benchmark adds 6.7 points to repeating last week, and the three machine learning layers add 3.5 points more (2.3, 0.9 and 0.4). The promotion plan adds 5.1 points in heavy promoted weeks, 1.1 in normal weeks and nothing in light promoted weeks. In heavy promoted weeks the benchmark is worse than repeating last week (52.2% against 55.5%), because an average washes out a promoted jump. In weeks 3 to 12 the calendar and the plan add nothing in promoted weeks, since the plan is not known there.

Lean. The champion still forecasts promoted weeks low even with the plan. In weeks 1 and 2 it sits 5% low on promoted weeks overall, 14% low on heavy promoted weeks, and 4%, 6%, 6% and 15% low on shelves that sell on 6 or 7 days in 85% or more, 60 to 85%, 30 to 60% and under 30% of weeks. The benchmark sits 11% to 41% low. This matches D35, where the model's promotion lift is the lowest of three measures on slower shelves.

The larger gap is beyond the plan. Promoted weeks after week 2 hold 34% of the units, and the champion forecasts them 17% low. Normal weeks in the same range are forecast 7% high. The two offset, so the overall lean of 3% low hides a real miss in promoted weeks. Knowing the promotion calendar further ahead is the lever, and Phase 6 can size it for leadership.

Limits. Accuracy is at store and item level, so it is lower than at item level. Promoted weeks 1 and 2 are 7% of the units. The selling frequency label for each shelf is read over the whole clean window, which includes weeks after the forecast date, so it is a description of the shelf and not an input to any forecast.

### D37. A longer promotion calendar is sized with a what if, and read as an upper bound

Three options were put on the table. Run the what if and then planner overrides (chosen), go straight to planner overrides, or go straight to the Phase 4 report. The what if is cheap, because the machine learning layer of the backtest took about 3 minutes, and it turns the biggest gap in D36 into a number leadership can act on.

Method. The champion was retrained in the Phase 3 backtest with the promotion plan known 4, 8 and 12 weeks ahead instead of 2. The series, forecast dates, training sample and settings are the same, so the only change is how far the plan reaches. In the backtest the plan is the promoted days that really happened, so every run assumes promotions go ahead exactly as agreed. Real calendars change, so the gains are an upper bound.

Check. The two week run is repeated and compared with the stored backtest forecasts. 99.5% of 2,293,728 cells agree within 0.01 units, the error is 32.999% in both runs, and 4 cells differ by more than 20 units (the largest by 54). Retraining noise is therefore far smaller than the gains below.

Lean, how far the forecast sat from what sold. Low means below, high means above:

| Reading | Plan known 2 weeks | 4 weeks | 8 weeks | 12 weeks |
|---|---|---|---|---|
| Promoted weeks 3 to 12 | 17.2% low | 15.1% low | 10.2% low | 5.3% low |
| Heavy promoted weeks 3 to 12 | 43.7% low | 36.5% low | 22.5% low | 9.7% low |
| Normal weeks 3 to 12 | 6.8% high | 5.3% high | 3.2% high | 0.3% high |

Accuracy (100% minus WAPE): all weeks 67.0%, 67.2%, 67.4% and 67.8%. Promoted weeks 3 to 12 move from 67.3% to 67.9%, heavy promoted weeks from 49.2% to 51.5%, and normal weeks 3 to 12 from 65.1% to 66.5%. Promoted weeks 1 and 2 slip from 73.1% to 72.3% as the plan lengthens.

What it says. A calendar known 12 weeks ahead adds under one point of accuracy overall. Its value sits in the lean. The low lean on promoted weeks falls from 17% to 5%, on heavy promoted weeks from 44% to 10%, and the high lean on normal weeks disappears. That is fewer stockouts in promoted weeks and less stock built up elsewhere, which an accuracy score understates. Each block of weeks the plan adds cuts the low lean inside that block by about 11 to 13 points (weeks 3 and 4 from 16.6% to 3.9% with a 4 week plan, weeks 5 to 8 from 16.5% to 4.9% with an 8 week plan, weeks 9 to 12 from 18.2% to 6.9% with a 12 week plan). The 8 week plan captures about 60% of the full improvement.

Limits. One backtest on one sample of 25,426 series. Promotions that change after they are agreed would shrink the gains. No chart has been drawn for this step yet.

### D38. The planner queue is ranked by units at stake and cut at 100 items

Three options were put on the table.

* **Ranked by units at stake, cut at 100 items.** Chosen. Every item gets five exposures in units for the next two weeks: promotion volume, the lift check gap, its forecast times its lean when it leans the same way each time, half the planning range for a new item, and the forecast of an item flagged for retirement review. A planner looks at an item once, so its units at stake are the largest of the five and not their sum. The top 100 go on the list with plain reason codes and the Phase 2 treatment.
* **Every item that trips a rule, unranked.** About 2,000 items trip the promotion rule alone, so a planner would drown.
* **Only items the automation owns, planner owned items apart.** Smaller, but a planner owned item with a large promotion problem would sit in a second list.

The length of 100 is a setting for this project and not a measured planner capacity. Units are used because the data holds no prices.

What it says. The top 100 items hold 36.0% of the units at stake and 12.2% of the forecast units. 61 are there mainly for a big promotion, 23 because the forecast has leaned the same way each time, and 16 because they are new items with low confidence. 46 are items the automation owns, 33 are planner owned, 16 are on new item watch and 5 are fully automated. Across all items, 1,973 trip the promotion rule, 408 the lean rule, 302 the lift check and 81 the new item rule. No retire review item has a forecast, so none trips.

18 of the 100 sit in a category with no clean read of promotion lift (produce and similar), so their promotion number comes from the model alone. Those lines carry a note.

Limits. The promotion exposure counts all the promotion volume of an item, and only part of it may be wrong. The production forecast has no actuals after its forecast date, so the queue has no tracking signal from the last few weeks. Ranking stays inside the two weeks where the plan is known.

### D39. Planner overrides get a log structure and a simulation of what they must get right

Three options were put on the table.

* **A break even hit rate, plus a rule comparison.** Chosen. On the Phase 3 backtest, simulate a fixed size override and sweep how often the planner moves the forecast the right way. The result is the hit rate an override needs before it pays. A rule that corrects the promoted week lean, learned on the first four forecast dates and tested on the last four, sits beside it. No planner skill is invented, and every simulated column starts with `sim_`.
* **One typical planner with an assumed hit rate.** A single headline number that rests on a hit rate that would have to be made up.
* **Log and queue only.** The cleanest on honesty, and it leaves the ladder of forecast value added one layer short.

The log. `docs/adjustment_log.md` defines 11 columns, and `src/adjustment_log.py` validates a log and scores it: hit rate, WAPE before and after, and points of accuracy added, by reason code or planner. It is tested on invented rows and the template is empty.

The simulation needs no random draws. An override changes a forecast by a fixed share up or down. If every override moved toward what sold the error would be one number, and if every one moved away it would be another. A planner who is right a share p of the time sits on the straight line between the two, and the break even is where that line crosses today's error.

| Override size | Hit rate needed in promoted weeks 1 and 2 |
|---|---|
| 10% | 60% |
| 20% | 73% |
| 30% | 87% |

At a 20% override the break even is 65% in heavy promoted weeks, 76% in light promoted weeks, 70% in promoted weeks 3 to 12 and 69% in normal weeks. A bigger override needs a better planner because it overshoots when the forecast was already close.

The room is small. Promoted weeks 1 and 2 are 7.3% of the units. A planner who was right every time with a 20% override would add 7.1 points of accuracy in those weeks and 0.5 points over all weeks, and one who was right 80% of the time would add 1.8 points in those weeks and 0.1 over all weeks. Promoted weeks 3 to 12 hold 34% of the units, where the plan is unknown, so there the ceiling is 2.5 points over all weeks at 20% and 2.0 at 10%. A longer calendar (D37) gives the model that information without a person.

The rule. Multipliers for heavy and light promoted weeks, on daily sellers and slower shelves, were learned on the first four forecast dates and applied to the last four. On the last four dates the rule changed accuracy by 1.8 points downward overall (25.4% error rose to 27.2%). It removed the lean on heavy weeks for daily sellers (10.5% low to 0.1%) and raised the error 3.1 points. For heavy weeks on slower shelves the multiplier learned early (1.37) overshot the one the later dates wanted (1.18), and the lean swung from 15.5% low to 16.0% high. The reason is visible in the data. On heavy promoted weeks for daily sellers the forecast sat above actual in 57% of cells and the typical forecast was 5% above actual, while the worst 5% of cells hold 64% of all units short. The lean comes from a few large spikes the model could not foresee, and a multiplier lifts every week including the many already forecast high enough.

Reading. A planner pays only when the override is small, aimed at a spike the planner knows about and the model cannot, and tracked in the log against these break even rates. A blanket multiplier does not pay. Simulated planners at 60%, 70% and 80% hit rates with a 20% override change accuracy by 3.9 points down, 1.4 down and 1.2 up on the same cells as the rule.

Limits. The planner is assumed to pick the right direction with probability p in every cell, which is generous. Real planners may be better on some items and worse on others, and only the log can say. The simulation covers promoted weeks and normal weeks, and not new items or supply changes.

## Phase 5: inventory and replenishment

You delegated the Phase 5 settings, so each choice below was made on the evidence, written down with its reason, and set so it can be changed in `src/inventory_inputs.py`.

### D40. Inventory is planned for each item across the account with a weekly order up to policy

Three options were considered.

* **Item across the account, weekly order up to.** Chosen. A manufacturer ships to the account's warehouse (D11), so the item across the account is the level it plans at, and item level forecasts are the more accurate ones (80.1% against 67.0% for one item in one store). Each week an item receives what has arrived, reviews its stock, orders up to a target, then demand happens. The target is the forecast over the lead time plus the review week, plus safety stock. Demand that stock cannot meet is lost.
* **Store level.** Store forecasts are 13 points less accurate, so the buffers would be much larger, and a manufacturer does not ship to stores.
* **A continuous reorder point.** The forecast and the data are weekly, so a weekly review matches them.

Cost is out of scope because the data holds no prices. Stock is measured in units and weeks of cover, and a week of cover is a week of average demand.

Simulated inputs. The data holds no lead times, delivery records or stock. These are simulated, prefixed `sim_`, and listed in `outputs/inventory/sim_assumptions.csv`. Lead times follow the type of item: 1 week for perishable items, 2 weeks for shelf stable food and household items, 4 weeks for non food ranges. Deliveries are late by 0, 1 or 2 weeks with probabilities of 90%, 8%, 2% (perishable), 80%, 15%, 5% (ambient) and 70%, 20%, 10% (non food). Stock on hand at the forecast date is drawn between 0.5 and 2 weeks of the first week's forecast, and each order already on the way is about one week of forecast give or take 10%.

### D41. One service target for every item, set at 95%

Three options were considered.

* **A flat 95%.** Chosen.
* **Class targets of 98% for A items, 95% for B and 90% for C.** The usual practice.
* **A flat 98% or 99%.**

The curve, scored on forecast dates the rule had not seen, reads as follows.

| Target for every item | Chance of no stockout in a window | Units filled | Weeks of safety stock |
|---|---|---|---|
| 90% | 89.3% | 97.0% | 0.74 |
| 95% | 94.5% | 98.3% | 1.18 |
| 97% | 96.7% | 98.9% | 1.59 |
| 98% | 97.9% | 99.2% | 1.95 |
| 99% | 98.9% | 99.5% | 2.48 |
| A 98%, B 95%, C 90% | 94.7% | 98.9% | 1.63 |

Class targets use 1.63 weeks and fill 98.9% of units, which a flat 97% matches with 1.59 weeks. The reason is arithmetic. If every unit of stock is worth the same, as it is without prices, then equal service for every item covers the most units for a given total stock. Class targets earn their place when items differ in value. 95% was chosen because 99% needs 2.1 times the stock for 1.2 points more of units filled, and 95% already fills 98.3%.

The service curve counts a shortage against the whole replenishment window, so a surplus late in the window offsets a shortage early in it. That is the planner's usual approximation. It gives a higher fill rate (98.3%) than the week by week simulation of D43 at the same design (96.0%).

### D42. Safety stock comes from real forecast errors over the replenishment window, with an allowance for known promotions

Forecast errors in neighbouring weeks repeat, so they are measured directly on the sum over the window (lead time plus the review week). For each item and forecast date in the Phase 3 backtest (27,611 item forecasts), the ratio of what sold to what was forecast over the window is kept by variability (X steady, Y variable, Z lumpy), by window length from 2 to 7 weeks, and by whether a promotion is known in the first two weeks (20% of the item's stores promote it). The safety stock is the service quantile of that ratio, less one, times the window forecast. That picks up the lean and the promotion effect found in Phase 4. A group with under 100 windows falls back to a wider group.

Service is judged out of sample by leaving one forecast date out at a time. Each of 8 dates is scored by a rule learned on the other 7, so the volatile run up to Christmas is tested like any other. Achieved service tracks the target: 84.6% for 85%, 94.5% for 95%, 97.9% for 98%, 98.9% for 99%. A first version that learned on the first four dates and tested on the last four looked too good (97.6% for a 95% target), because the first four include December and the last four are calm, so it was replaced.

Extra stock for a 3 week window at 95%, as a share of the window forecast:

| Items | Normal weeks | A promotion is known |
|---|---|---|
| Steady | 26% | 37% |
| Variable | 56% | 175% |
| Lumpy | 54% | 184% |

Does the allowance work? In promoted windows at a 95% target, A items reach 93.1% service with the allowance against 90.8% without, and 97.6% of units filled against 96.3%. B items reach 95.5% against 93.6%, and C items 95.4% against 93.2%. The allowance moves stock to where it is needed: A items hold 1.30 weeks of safety stock in promoted windows (0.95 without it) and 0.89 weeks in normal windows (1.17 without it).

The Phase 4 question of whether the planning range holds in promoted weeks has an answer. In weeks 1 and 2 the range holds 83% of the time, promoted or not. In weeks 3 to 12 it holds 75% in promoted weeks against 80% in normal weeks, and 19% of promoted item weeks sell above the top of the range against 5% of normal weeks.

### D43. The next 12 weeks are simulated with real error runs and simulated supply

The 12 weeks from 14 August 2017 were played forward 500 times for each of 3,859 items. Demand in a week is the forecast times a real error. An error is a 12 week run of what sold divided by what was forecast, taken from one item at one past forecast date, matched on variability and on whether a promotion was known. Taking the whole run keeps the lean, the way errors repeat and the heavy tail, and a ratio above 10 is capped. Lead times, late deliveries and starting stock are simulated (D40). The same futures are used in every scenario.

Base case: 92.4% of demand filled and 7.6% lost, an average chance of 11.6% that an item runs out in a given week, and 1.1 weeks of stock on average. Adding one cause at a time shows where the loss comes from.

| Run | Lost units, share of demand |
|---|---|
| Demand error only, every item starting at its target, no late delivery | 4.0% |
| Plus a simulated starting stock | 4.1% |
| Plus simulated late deliveries (the base case) | 7.6% |

So simulated late deliveries cause 46% of the loss. The first row is the 95% design working as intended, with an average weekly chance of 5.5% against a design of 5%.

The share of items short in a week is under 1% in week 1, 4% in week 2 and 12% in week 3, then 13% to 15%. Grocery I (1.6 million units) and beverages (1.3 million) hold 56% of the 5.2 million lost units. Steady items lose 6.1% of their demand, variable items 14.6% and lumpy items 19.6%. The 12 items with the most lost units are all A items, 8 of them variable or lumpy. 6 of the 12 are on the Phase 4 planner queue, and 20 of the top 50. The two largest are planner owned beverages with a balanced lean and almost no promotion, which the queue gave 23 and 0 units of exposure against a cut of 1,848. The stockout list should sit beside the queue in the demand review.

The level of every simulated result rests on the simulated inputs. Comparisons between scenarios and between items use the same inputs and hold more firmly than the levels.

### D44. Scenarios cover demand and lead times, and the promotion calendar is priced in stock

Seven scenarios were run on the same futures. "Planned for" means the order policy knows about the change.

| Scenario | Units filled | Lost, share of demand | Safety stock |
|---|---|---|---|
| Base case | 92.4% | 7.6% | 6.3 million units |
| Demand 20% higher, not noticed | 86.5% | 13.6% | 6.3 million |
| Demand 20% higher, noticed after 2 weeks | 90.8% | 9.2% | 6.3 million |
| Lead times 1 week longer, not planned for | 80.7% | 19.3% | 6.3 million |
| Lead times 1 week longer, planned for | 92.4% | 7.6% | 9.2 million |
| Lead times 2 weeks longer, not planned for | 68.3% | 31.7% | 6.3 million |
| Lead times 2 weeks longer, planned for | 88.0% | 12.0% | 12.1 million |

A changed lead time has to reach the order policy at once. Planning for a lead time 2 weeks longer needs 1.9 times the safety stock and still leaves the fill rate at 88.0%.

The promotion calendar. Each retrained forecast from the Phase 4 what if (D37) was turned into the safety stock needed for the same 95% service, on the 650 item sample with real demand. Net of promoted and normal windows, a calendar known 4, 8 and 12 weeks ahead cuts safety stock by 10%, 11% and 10% for a 3 week window, and by 18%, 23% and 25% for a 5 week window. For a 2 week window the saving is 0% to 5%, which is noise, because a 2 week plan already covers it. The calendar has to reach at least as far as the replenishment window, and 8 weeks gets about 90% of the full saving for the longest lead times. Promoted windows need 19% to 38% less stock and normal windows 4% to 13% more, because once promoted weeks are forecast properly normal weeks lose the cushion of the old lean. The result is an upper bound, since the backtest promotions ran as agreed.

Limits. The account's stock is one pool per item. Lost demand is never recovered. The calibration rests on 8 forecast dates with one Christmas. No prices, costs or holding costs are assumed.

## Phase 6: S&OP decision framework

You chose the supply treatment, the set of asks and the memo format. The rest follows from those choices, and each decision below records its reason and what it costs.

### D45. Supply is shown as a requirement, and no capacity is assumed

Three options were considered.

* **Show the requirement against the recent run rate.** Chosen. Each option is run on the Phase 5 futures with no cap on supply, and its weekly orders are set against the average weekly sales of the last 12 weeks on the same shelves (5.86 million units). The answer reads as headroom, for example "7.7% above the run rate in the busiest week".
* **Simulate a capacity ceiling.** The ceiling would be a figure invented for this project, and the director does not know the project content. A made up ceiling would set which items run short, so the result would reflect the assumption.
* **Skip the supply side.** The reconciliation step of S&OP would be missing.

Cost: the memo cannot say which options are feasible. It says what each one asks of supply, and the question of the real ceiling is left to the business. The run rate is the sales of the series the production forecast covers, so the plan and the reference describe the same shelves (the plan sits 3.8% under it, which matches the 4% of Phase 3).

### D46. Every option is sized on the same futures, in units, weeks of supply and points of demand

The Phase 5 simulation is re-run with one change at a time, using the same 500 futures, so a difference between options comes from the option.

* Service target: 90%, 95%, 97%, 98%, 99% and 99.5% for every item.
* Delivery reliability: simulated late deliveries kept, halved and removed. Each late delivery is kept with a fixed probability, drawn once, so the three runs share the same lateness.
* Reaction speed: demand 20% higher with the forecast raised after 1, 2, 4 and 8 weeks, and never.
* Promotion calendar: the Phase 5 saving for each replenishment window, applied to the simulated safety stock of each lead time group. Perishable items, with a 2 week window, take zero because the plan they already have covers it.
* Planner time: the Phase 4 queue and the Phase 5 stockout list, compared on expected lost units.

A supply requirement is the extra orders each option places over 12 weeks against the 95% base case, divided by the weekly run rate. The unit is weeks of supply, which needs no price.

Cost: the service sweep in the full simulation gives a different curve from the backtest curve of D41, because late deliveries are in it. At 95% the full simulation loses 7.6% where the backtest at the same target fills 98.3% of units, and the gap is late deliveries and the random starting stock, which the backtest does not have. Both curves are shown and the difference is explained in the memo. Item errors are drawn independently, so the total across items moves less than a shock that hits every item. The demand scenarios stand in for such shocks.

### D47. Five asks, ranked, each with one recommendation

Five asks were chosen over three, because each already had a number from Phases 4 and 5, and the planner and reaction speed asks are the ones a planning lead can act on in the cycle.

| Ask | Recommendation | Main reason |
|---|---|---|
| Service target | Keep 95% for every item | 99% holds 2.1 times the stock to win back 4.2 points, and 7.6% lost at 95% in the simulation is mostly delivery |
| Delivery and lead times | Share delivery records, aim to halve late deliveries, pass lead time changes to the order policy at once | Halving is worth 2.0 million units of stock, and an unplanned 1 week change loses 19.3% against 7.6% |
| Promotion calendar | Lock 8 weeks ahead for promoted items, never less than 4 weeks | 4 weeks captures the stock saving (0.5 million units), 8 weeks takes the lean about 60% of the way down |
| Planner time | Review 100 queue items plus the top 50 stockout items weekly, log every override, set no blanket multiplier | Coverage of expected lost units rises from 12% to 21% for 30 more items |
| Reaction speed | Weekly exception check, act within 1 to 2 weeks when demand runs 20% over | Each week of delay costs about half a point of demand |

Options set aside: a flat 99% target (stock grows faster than service), class targets without prices (they use the same stock as a flat 97%, D41), a 12 week calendar lock (it asks the commercial team for the most and the stock saving does not grow past 4 weeks), and a blanket forecast multiplier for promoted weeks (it lost 1.8 points of accuracy on later dates, D39).

Cost: no ask carries a price. Two recommendations are the most likely to move when prices arrive, the flat 95% target and the 8 week lock.

### D48. How the simulated levels are read

The simulated lead times, late deliveries and starting stock set the level of every result, so the memo leans on differences between options and on totals more than on a single week. The weekly shape of orders in the first weeks reflects the simulated starting stock. When the order policy is told of a longer lead time it fills the longer pipeline at once, which shows up as a large order in one week (2.4 times the run rate for 1 week longer, 3.8 times for 2 weeks longer). A real plan would spread the build. That spread was not tested and the memo says so.

Weekly orders of the package: orders are 5.4% under the run rate over 12 weeks, because the plan sits 3.8% under recent sales and stock on hand covers part of the early weeks, and the busiest week is 7.7% above it.

## Phase 7: Power BI cockpit

### D49. A star shaped set of tables, built by code, with a spec and no .pbix

A report file cannot be produced from code, so Phase 7 delivers the tables, the relationships, the measures and the page layout in `powerbi/README.md`. The tables are built by `src/powerbi_export.py` from results already saved, with three small dimension tables (item, category, week) and number tables that join to them. Category names were standardised (upper case, no space after a comma) because three files spelled them differently. A key check stops the export when a fact table holds an item, category or week the dimension lacks.

Options set aside: loading the existing output files as they are (category names would not match, so a category slicer would drop rows), and a single wide table (it would repeat item attributes 46,308 times and make measures harder to check). Each measure in the spec was recomputed from the exported tables and its check value written beside it.

No money measure exists, because the data holds no prices.

### D50. One proof folder per business question

`reports/proof_by_question/` holds copies of the charts for each of the eight questions, numbered in reading order, with a short answer page and a status that names the limits. It is rebuilt by `python -m src.proof_pack`. The originals stay in `reports/figures/`.

## Robustness checks

### D51. Test the simulated inputs one at a time, and report what moved

Lead times, late deliveries and starting stock are simulated, so the levels depend on them. `src/sop_sensitivity.py` moves each in turn (late deliveries at 0.5, 1.5 and 2 times the simulated rate, lead times one week shorter and longer, starting stock at 0.5 and 1.5 times) on the same 500 futures and the same late delivery draws, and reruns the 95%, 97% and 99% targets and the demand rise runs. Two things were chosen on purpose. One input moves at a time, so a change can be traced to it. The results are read as rankings and ranges, and no probability is put on any setting, because there is no basis for one.

Options set aside: a full grid of all inputs together (hundreds of runs and nothing a reader could trace), and random draws of the inputs (it would hide which input matters).

Result: the order of the service steps, the direction of Asks 1, 4 and 5 and the benefit of Ask 2 held in all eight settings. The levels moved a lot. The loss at a 95% target ran from 6.0% to 10.7%, and the share caused by late deliveries from 31% to 61%.

### D52. State every trade off as a break even ratio, with no price

The project assumes no price, so money cannot be used. `src/sop_breakeven.py` states each option as units of extra stock (or extra shipments) per unit of sales won back. An option pays when the value of a lost unit divided by the cost of holding a unit is above that ratio. Finance can set the ratio against its own figures. Options set aside: assumed prices or a range of assumed prices, because any range would be a guess presented as an assumption.

The ratios use the 12 simulated weeks. Stock keeps protecting after week 12, so for stock they are a ceiling on the break even.

### D53. Whole lot ordering is tested as a number of weeks of forecast

The data holds no pack sizes or minimum orders. `src/order_rules.py` rounds every order up to a whole number of lots, where a lot is 0.5, 1, 2 or 4 weeks of the item's average forecast. Options set aside: pack sizes drawn at random (it would add a made up input without a basis) and a minimum order only (a lot covers a minimum order and a case size together). Result: lots behave like extra safety stock. The base case is unchanged because it uses any size, and a rerun of Phase 5 reproduced its outputs exactly.

### D54. Add scaled error and range scores, and report where the champion does not win

WAPE follows units, so slow sellers carry little weight. `src/forecast_scores.py` adds the scaled error (MASE), the interval score and the quantile loss. The scaled error shows the machine learning champion does not beat Croston or TSB on occasional and lumpy series, which are 13% of series and about 3% of units. The champion was not changed, because it wins where the volume is and a change needs a new backtest. The finding is reported in the Phase 3 report and in `docs/limitations_register.md`. Options set aside: swapping the method for those series at once (it would change published forecasts without a test).

### D55. Keep one register of limitations

`docs/limitations_register.md` lists every limit once, with its size, what the tests show and the real record that would remove it. The reports keep their own short limit lists and point to it.

### D56. Repeat the validation strictly in time

A reviewer pointed out that three checks let a tested date learn from outcomes that were not yet known on it: the range calibration (first five dates, whose later weeks end in May 2017), the safety stock rule (leave one date out, so it learns from later dates) and the champion choice (made on all eight dates). `src/strict_validation.py` repeats each under one rule, that a forecast issued on a date may use only outcomes that had happened by that date. Results: range coverage 82.0% at store level and 81.6% at item level against the 80% target, with the champion also chosen from known outcomes, the champion chosen from known outcomes (TSB for occasional and lumpy series) within 0.1 points of the full choice, and safety stock at 95% filling 99.1% of units against 99.0% with 10% more stock. The headline results stand. The main pipeline keeps its design, and the strict checks are reported as a sensitivity in `docs/limitations_register.md`, row 8. Only the 95% safety stock target was repeated.

### D57. Charge stock on the average held, not on the safety stock target

A reviewer pointed out that the break even ratios divided the rise in the safety stock target by the sales won back, as though the whole rise were held for the period. The target is a level to order up to. Stock is drawn down and sold, so the stock held on average is lower: for a 99% target 5.2 million units against a 7.0 million unit rise in the target. Holding cost is charged on stock held over time. `src/sop_breakeven.py` now uses the simulated average stock for the service steps (99% against 95%: 1.8 units per unit won back, down from 2.5) and keeps the target based ratio in the text. The service steps, the delivery option and the eight sensitivity settings all use the average stock held (sensitivity range for 99% against 95%: 1.1 to 3.5, base 1.8). The calendar saving still counts the target and is a ceiling. Ratios are trade offs in units, not profit thresholds.

## Open decisions for the next phases

These are proposed and not yet agreed.

* **Forecast scope.** Full store and item forecasts for roughly 150,000 active series are possible with fast statistical methods but not with heavier ones. The proposal is to segment first (Phase 2), then give every active series a statistical forecast, and run machine learning and the slower methods on the segments where they can change a decision.
* **Forecast horizon.** 12 weeks ahead from the week starting 7 August 2017, scored at 4, 8 and 12 weeks.
* **Promotion visibility.** The test file shows promotion flags 16 days ahead, which suggests a promotion calendar locked about two weeks out. Backtests will assume promotions are known 2 weeks ahead and unknown beyond that.
