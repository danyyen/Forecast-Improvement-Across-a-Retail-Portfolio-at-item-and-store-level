# Data profile and scope

## Read this first

**The question.** How clean is the data, exactly which dates, stores and items are used, and which kind of series gets which forecast?

**Who it is for.** Anyone reviewing the project, such as a senior leader, a data owner or a new analyst. It is the page to open when a reviewer asks "can we trust this?".

**What to read before it.** Nothing. It summarises Phases 1 to 3 in one place. Technical words are explained in `docs/glossary.md`, and the full story of the cleaning is in `reports/phase1_data_understanding.md`.

**What it hands on.** The tables in `outputs/profile/`, which load straight into Power BI, and the rule for which method forecasts which series.

**Three words used here.** A *series* is one item in one store. An *outlier* is a value far from the rest, and the project caps the extreme ones and keeps the original beside it. A *duplicate* is the same record appearing twice.

This note answers three questions that come up in every review of a forecasting project. How clean is the data? Exactly which dates, stores, items and series do we use? Which kind of series gets which forecast, and who owns the number?

Every number comes from `python -m src.data_profile`, which writes plain CSV files to `outputs/profile/`. The charts are drawn by `walkthroughs/04_data_profile.py`. The CSV files load straight into Power BI.

## The short answers

| Question | Answer |
|---|---|
| How many sales lines? | 125,497,040 daily lines in 7 files, 1.07 billion units |
| Which dates? | Daily sales run from 1 January 2013 to 15 August 2017. Every model learns from the clean window that starts in the week of 8 June 2015. The last complete week is the week of 7 August 2017 |
| How many weeks of history do the models use? | 114 weeks. Segments are measured on the last 52 weeks. Seasons are read from two yearly cycles |
| How many stores? | 54, in 16 states, in five store types |
| How many items? | 4,036 sold in 33 categories. 24% of the item list is perishable |
| How many series? | 174,595 store and item series. 154,545 are still selling and 148,677 get a forecast |
| How many missing values? | Two fields out of 30. The promotion flag is blank on 17.3% of sales lines, all before April 2014. The oil price is blank on 43 days |
| How many duplicates? | None, in all 7 files |
| How many outliers? | 283 store and item weeks, 0.07% of units, capped. The originals are kept |
| Which method forecasts what? | One machine learning model forecasts steady, variable, occasional and lumpy series. New series get a flat recent average. Stopped series get no forecast |

## 1. The data at a glance

![The data in numbers](figures/dp_01_fact_sheet.png)

Seven raw files. The sales file is the one that matters. The others describe stores, items, holidays, oil prices and customer traffic.

| File | What it holds | Rows | First date | Last date | Duplicate rows | Missing cells |
|---|---|---|---|---|---|---|
| Daily sales | Units by store, item and day | 125,497,040 | 2013-01-01 | 2017-08-15 | 0 | 21,657,651 |
| Promotion plan (test file) | Promotion flag for the 16 days after the history | 3,370,464 | 2017-08-16 | 2017-08-31 | 0 | 0 |
| Stores | City, state, type and cluster | 54 | | | 0 | 0 |
| Items | Category, class and perishable flag | 4,100 | | | 0 | 0 |
| Transactions | Customer transactions per store and day | 83,488 | 2013-01-01 | 2017-08-15 | 0 | 0 |
| Oil price | Daily oil price | 1,218 | 2013-01-01 | 2017-08-31 | 0 | 43 |
| Holidays and events | National, regional and local days | 350 | 2012-03-02 | 2017-12-26 | 0 | 0 |

The daily sales file has no row when nothing sold. It has no zero lines at all, so a missing row can mean zero demand, a closed store, an item that was not on the shelf, or a problem in the data. Phase 1 explains how each case is told apart.

## 2. How clean is the data

![Seven quality checks](figures/dp_02_quality_scorecard.png)

### Missing values

Only two fields out of 30 columns across the seven files have a missing value.

| File | Field | Missing | Share | Cause |
|---|---|---|---|---|
| Daily sales | Promotion flag | 21,657,651 | 17.3% | Not recorded before April 2014. Not one line is blank from 1 April 2014 |
| Oil price | Price per barrel | 43 | 3.5% | The file holds weekdays only. Every blank is a US market holiday such as Thanksgiving, Memorial Day or Christmas |

A second kind of missing data is invisible in the raw files. The sales file has no row for a week with no sales, so I count blank weeks in the weekly history instead. That history holds 27,048,606 store, item and week rows. 1,178,108 of them (4.4%) have no usable sales. 1,017,872 are items missing from the data (3.8%), and 160,236 are a store that was dark or in its opening week (0.6%). Both are treated as unknown, never as zero demand. 2,647,522 of the remaining 25,870,498 usable weeks (10.2%) are true zeros.

### Duplicates

None. The check counts rows against the unique key of each file (date, store and item for sales and for the promotion plan, store for the store list, item for the item list, date and store for transactions, date for oil, and every column for holidays). 128,956,714 rows were checked. The weekly history also has no duplicate key.

### Outliers

A daily sales line is small. Half are 4 units or less, nine in ten are 18 or less, and 99 in 100 are 71 or less. A few are very large.

| Size of a daily line | Lines | How rare |
|---|---|---|
| Over 100 units | 626,348 | 1 in 200 |
| Over 500 units | 17,090 | 1 in 7,300 |
| Over 1,000 units | 3,204 | 1 in 39,000 |
| Over 5,000 units | 125 | 1 in 1,000,000 |
| The largest | 89,440 | one line |

The weekly rule caps a store and item week that is above 500 units and more than 20 times the item's normal busy week. It caps 283 weeks, 0.07% of units, and keeps the original number beside the capped one. The rule leaves short lived items alone, so the largest line of all (the 89,440) stays in the data. It belongs to a short lived item in one store that stopped selling in January 2017, so it sits outside every forecast.

![How much cleaning changed](figures/dp_03_what_we_changed.png)

There are 7,795 return lines, 143,581 units in all. They stay in their own column, so demand means gross sales. 8.2 million lines (6.5%) hold fractions, which are goods sold by weight. Units are therefore a mix of counts and kilos.

### Descriptive statistics

| Measure | Values | Missing | Mean | Std | Min | 25% | Median | 75% | 90% | 99% | Max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Units per daily sales line | 125,497,040 | 0 | 8.6 | 23.6 | −15,372 | 2 | 4 | 9 | 18 | 71 | 89,440 |
| Units per store, item and week (usable weeks) | 25,870,498 | 1,178,108 | 41.0 | 98.6 | 0 | 6 | 18 | 42.6 | 93 | 375 | 89,440 |
| Customer transactions per store and day | 83,488 | 0 | 1,694.6 | 963.3 | 5 | 1,046 | 1,393 | 2,079 | 3,071 | 4,862 | 8,359 |
| Oil price (US dollars per barrel) | 1,175 | 43 | 67.7 | 25.6 | 26.2 | 46.4 | 53.2 | 95.7 | 103.1 | 108.0 | 110.6 |

The average is well above the median in every sales measure, which is what a few large sellers do to an average.

## 3. Which dates and which series we use

![Date ranges used](figures/dp_05_dates_used.png)

| Step | Dates | Weeks |
|---|---|---|
| Sales data we have | 1 Jan 2013 to 15 Aug 2017 | 241 |
| Clean window used by every model | week of 8 Jun 2015 to week of 7 Aug 2017 | 114 |
| Segments measured on (Phase 2) | week of 15 Aug 2016 to week of 7 Aug 2017 | 52 |
| Seasons read from (Phase 2) | week of 8 Jun 2015 to week of 5 Jun 2017 | 105 |
| Test forecasts scored on (Phase 3) | 8 test dates from 31 Oct 2016 to 15 May 2017, each looking 12 weeks ahead, scored on weeks 7 Nov 2016 to 13 Aug 2017 | 40 |
| Forecast for the next 12 weeks | week of 14 Aug 2017 to week of 30 Oct 2017 | 12 |

The clean window starts in June 2015 because a quarter of the range goes missing from the sales data on four occasions before then. Phase 1 has the evidence. Every series, old or new, is judged on the same footing from that week on.

### Stores, items and series

| Measure | Value |
|---|---|
| Stores | 54, in 16 states and 22 cities, in 17 clusters |
| Items that sold | 4,036 (4,035 in the weekly history) |
| Categories | 33. The ten biggest carry 93.5% of units |
| Perishable items | 986, which is 24% of the item list |
| Store and item series in all | 174,595 |
| Series still selling | 154,545 (145,220 established and 9,325 new) |
| Series that stopped selling | 20,050 |
| Series with a forecast | 148,677, covering 3,859 items |
| Series per store | 2,553 to 3,677, median 3,344 (series still selling) |
| Stores per item | median 52, up to 54 (series still selling) |

How much history the series still selling have:

| History | Series | Share |
|---|---|---|
| About two years (90 or more of the last 104 weeks usable) | 122,525 | 79% |
| One to two years (52 to 89 weeks) | 11,860 | 8% |
| Six to twelve months (26 to 51 weeks) | 10,814 | 7% |
| Under six months | 9,346 | 6% |

The five store types:

| Type | Stores | Series still selling | Share of units |
|---|---|---|---|
| A | 9 | 30,299 | 32.9% |
| B | 8 | 22,549 | 13.9% |
| C | 15 | 33,704 | 14.8% |
| D | 18 | 56,936 | 32.2% |
| E | 4 | 11,057 | 6.2% |

The ten biggest categories, by share of units:

| Category | Items | Perishable | Share of units |
|---|---|---|---|
| Grocery I | 1,289 | no | 29.6% |
| Beverages | 604 | no | 22.7% |
| Produce | 306 | yes | 15.0% |
| Cleaning | 446 | no | 8.0% |
| Dairy | 242 | yes | 5.9% |
| Bread and bakery | 134 | yes | 3.5% |
| Poultry | 54 | yes | 2.5% |
| Meats | 84 | yes | 2.3% |
| Deli | 91 | yes | 2.0% |
| Personal care | 153 | no | 2.0% |

### How big the series are

A series is one item in one store. Most are small, and a few are large.

![Series by size](figures/dp_04_series_sizes.png)

53% of the established series sell under 20 units a week and carry 12% of the units. The 8% of series that sell 100 units or more carry 45%.

### Where the 174,595 series go

![Series by outcome](figures/dp_06_series_outcomes.png)

| Outcome | Series | Share of series | Share of units |
|---|---|---|---|
| Full forecast | 139,951 | 80.2% | 92.7% |
| Flat recent average | 8,726 | 5.0% | 1.8% |
| No forecast: stopped selling | 20,050 | 11.5% | 3.8% |
| No forecast: too many blank weeks | 5,248 | 3.0% | 1.7% |
| No forecast: under 4 weeks of history | 620 | 0.4% | 0.0% |

Units are the last 52 weeks. The forecast covers 94.5% of them, and 97.8% of the units sold in the last 12 weeks, because the stopped series sold earlier in the year and nothing recently. The 5,248 series with too many blank weeks are established series whose recent history has holes (a dark store, or items missing from the data) or no sale in the last 8 weeks. They go on an exception list.

## 4. Which kind of series gets which forecast

Two segmentations work together. The kind of demand, judged from the 52 weeks before each forecast date, picks the method. The planning treatment of the item, from Phase 2, decides who owns the number.

![Method by kind of demand](figures/dp_07_method_by_demand.png)

The four kinds of demand were tested against a simple benchmark, a 13 week average with a calendar adjustment, and against methods built for slow sellers (Croston and TSB). One machine learning model won all four. Two rules decided it. A method has to beat a simpler one by more than a point of error, and a method that leans 5% or more in one direction does not qualify, because it builds stock or stockouts.

| Kind of demand | Model error | Simple average error | Model lean | Share of scored units |
|---|---|---|---|---|
| Steady | 28.9% | 30.6% | 2.9% low | 87.3% |
| Variable | 58.4% | 79.6% | 4.2% low | 8.6% |
| Occasional | 55.3% | 55.5% | 1.6% low | 2.8% |
| Lumpy | 91.9% | 115.9% | 3.5% high | 1.3% |

For occasional demand TSB scored 52.7%, better than the model, but it leans 8% low and fails the lean limit. For steady demand the gain is small, 1.7 points over the benchmark and 1.4 over Croston, which is enough to pass the one point rule. Share of scored units differs from the share of all units in the table above, because the test covers only series that qualified at each date.

The planning range around each forecast comes from past misses. For weeks 1 to 4 it runs from 57% below to 57% above a normal week's sales for steady series, 86% either side for variable, and wider still for occasional (about 160%) and lumpy (about 240% low and 200% high). The width shows how little one store's week can be predicted, and it is the reason lumpy items need a stocking rule.

### Who owns the number

![Planning treatment](figures/dp_08_planning_treatment.png)

The treatment does not change the model. It changes how much a planner touches the result. The next table counts series, with the treatment of the item down the side and where the series ended up across the top.

| Treatment | Steady | Variable | Occasional | Lumpy | Flat average | Under 4 weeks | Blank weeks | Stopped |
|---|---|---|---|---|---|---|---|---|
| Planner owned | 9,273 | 6,220 | 1,087 | 753 | 707 | 11 | 631 | 588 |
| Automated, exceptions reviewed | 74,346 | 9,909 | 3,886 | 2,191 | 3,189 | 129 | 3,454 | 5,817 |
| Fully automated | 17,377 | 4,469 | 6,459 | 3,981 | 1,857 | 69 | 1,163 | 7,480 |
| New item watch | 0 | 0 | 0 | 0 | 2,973 | 411 | 0 | 107 |
| Retire review | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6,058 |

Planner owned items carry a large share of the variable series, which is why a planner owns them. Fully automated items carry most of the occasional and lumpy series, which are small in volume and run on stocking rules.

## Limits and questions

* The data holds no prices or costs, and none are assumed. Importance is ranked on units, so a bottle of water counts the same as a bottle of olive oil.
* Units are a mix of counts and kilos. A planner would convert weighed goods to a common unit before comparing categories.
* The test set is 650 items. The accuracy figures above are weighted back to the whole range, and the method comparison carries a small optimism because the champion was chosen on the dates it is scored on. The planning ranges were set and judged on separate dates, and a strict repeat that used only outcomes known on each date gave the same result (`docs/limitations_register.md`, row 8).
* The kind of demand is judged at each forecast date. The Phase 2 labels, which look at the latest year, differ slightly for the same series.
* Which of the 393 planner owned items already have a named planner and a promotion calendar with the account? The treatment table assumes they do.
* Are the 5,248 series with blank weeks stores that need a visit, or a data problem to fix first?
