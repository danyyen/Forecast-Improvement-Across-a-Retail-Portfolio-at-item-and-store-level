# Phase 2: Which items need a planner, and which can run on their own

## Read this first

**The question.** A planner has a few hours a week and thousands of items. Which items deserve a person's attention, and which can run on a computer forecast?

**Who it is for.** Planners, analysts and leaders who need to see how a product range is sorted before it is forecast. No forecasting background is needed.

**What to read before it.** `reports/phase1_data_understanding.md`, for the weekly history this phase reads. Technical words are explained in `docs/glossary.md`.

**What it hands to the next phase.** A label for every item and every store and item series: how important it is, how steady, what kind of demand it has, whether it has a season, how often it is promoted, and who owns its forecast. Phase 3 uses the labels to choose forecasting methods, and Phase 4 uses them to rank a planner's queue.

**The idea in one paragraph.** A hospital sorts patients as they arrive. Some need a doctor now, some a nurse, some only advice. This phase sorts items the same way, so that planner time goes where a wrong forecast costs most.

## What was sorted

The range is 4,035 items sold through 54 stores. An *item* is one product across the whole chain. A *series* is one item in one store, and there are 174,595 of them. Of these, 145,220 are established, 9,325 are new to a store (under 26 weeks) and 20,050 have stopped selling.

Everything is measured on the last 52 weeks to 7 August 2017, because a planner cares about how a product behaves now. In a manufacturer's terms, the work splits the range into items a planner touches and items that run without a touch.

Reproduce it with `python -m src.segment` and the cells in `walkthroughs/02_segmentation.py`.

## Six findings

**1. The volume is concentrated, though the tail is shallow.**
1,658 items (43%) make 80% of the units. The next 1,081 (28%) make 15%, and the last 1,157 (30%) make 5%. A textbook grocery tail is longer. This range is already a set of sellers.

This ranking is called *ABC*. Items are ranked by yearly units and added up from the top. A is the first 80% of units, B the next 15% and C the last 5%. The idea comes from the Pareto principle, that a small share of items carries most of the volume.

![Share of items and units by ABC class](figures/p2_03_concentration.png)

**2. Two thirds of the volume is important and steady.**
Crossing importance with how much weekly demand swings, 67% of units sit in A items with steady demand. A items that swing moderately or a lot carry another 13%. That 13% is where forecast error costs the most.

The swing is measured by the *coefficient of variation*, which is the typical weekly swing divided by the average. Two items can both sell 100 a week, one as 95, 105, 98, 102 and the other as 0, 200, 10, 190. The averages match and the behaviour does not. Items are then called *X* (steady), *Y* (in between) or *Z* (erratic).

![Share of units by item importance and variability](figures/p2_04_importance_by_variability.png)

**3. Most series sell steadily.**
72% of series sell nearly every week in similar amounts, and they carry 85% of volume. Variable series (15%) carry 13%. Occasional and lumpy series, the ones with many empty weeks, are 13% of series and 3% of volume. The statistical engine in Phase 3 can use one family of methods for most of the volume.

Two questions place a series in one of four kinds of demand. How often does it sell, and how even are its sale sizes? Think of a bus route. A bus every ten minutes with a normal crowd is *steady*. The same bus sometimes packed is *variable*. A bus once an hour with a normal crowd is *occasional*. A rare bus that sometimes carries a football team is *lumpy*.

![Four kinds of demand](figures/p2_01_four_kinds_of_demand.png)

![Share of series and units by demand pattern](figures/p2_02_demand_patterns.png)

**4. Planners should own 393 items, 10% of the range, carrying 19% of the volume.**
An A item goes to a planner when its demand is not steady (269 items), when it is promoted on 30% or more of its selling days (127 items), or when it has a strong repeating season (74 items). Some items meet more than one test. 2,299 further A and B items carry 74% of volume and run on automation, with a planner reviewing the exceptions. 1,087 C items carry 5% and run untouched. 117 items are under 26 weeks on the range and need a launch watch. 139 items no longer sell anywhere and are due for a retire review.

These five groups are called *treatments*, and the table further down explains each.

![Share of items and units by planning treatment](figures/p2_05_planner_treatment.png)

The list is in `outputs/item_segments.csv`, one row per item, and is ready for Power BI. Grocery I (141 items), beverages (99) and cleaning (36) lead the planner owned list. 78 of the 393 items are perishable, which means they spoil, so over supply turns into waste.

**5. Few items have a season that repeats, and two thirds of those peak in December.**
Of the 2,988 items with two clean years, 215 (7%) have a monthly pattern that repeated in both years and is big enough to matter. Another 417 show a milder version. 143 of the 215 strong seasonal items peak in December. Liquor, wine and beer (40% of its items) and frozen foods (24%) lead. 1,047 items (26%) cannot be judged, because they were launched recently or sit among the items missing from the data before mid 2015. They are treated as non seasonal until two clean years exist.

![Peak month of strongly seasonal items](figures/p2_06_seasonal_peak_months.png)

**6. Promotions come in two kinds, and cluster on Wednesdays and Fridays.**
12% of selling days were promoted in the last year. 28% of series had no promotion, 25% a light one (under 10% of days), 37% a moderate one (10% to 30%) and 10% a heavy one. Among series with any promotion, 57% promote mostly in runs of a week or more, and 43% mostly in short deals. Wednesday carries 18% promoted lines and Friday 15%, against 10% to 12% on the other days.

![Share of sales lines on promotion by weekday](figures/p2_07_promotions_by_weekday.png)

A first look, before any adjustment: a typical series sells 1.9 times as much in a week with four or more promoted days as in a week with none, and 1.4 times as much in a week with one to three promoted days. This is a raw ratio. Promotions are placed in busy periods and on items that already sell well, so it overstates what a promotion adds. Phase 4 measures uplift properly.

## How the segments are defined

Each rule below was chosen to match common planning practice, so that the labels mean the same to any planner. The reasoning for each is in `docs/decision_log.md`.

| Dimension | Rule | Why this rule |
|---|---|---|
| Importance (ABC) | A reaches 80% of units, B the next 15%, C the rest. Based on the annual run rate over the last 52 weeks. The *run rate* is the average sales per week over a recent stretch. | The usual convention. Units are used because the data has no prices. |
| Variability (XYZ) | Coefficient of variation of weekly units. X up to 0.5, Y up to 1.0, Z above. | The usual cut offs, so the classes mean the same to any planner. |
| Demand pattern | Steady, variable, occasional, lumpy, from how often a series sells (1.32 weeks) and how even its sale sizes are (0.49). | Syntetos and Boylan values, the standard for choosing between regular and intermittent methods. *Intermittent* demand is demand with many zero weeks. |
| Seasonality | Strong when the monthly shape repeats in both of the last two years (correlation 0.7 or more) and the swing is large (0.15 or more). Some at 0.5 and 0.08. | Asks the practical question. A weekly decomposition was tried and called 99% of items seasonal, so it was dropped. |
| Promotion exposure | Share of selling days on promotion. None, light under 10%, moderate under 30%, heavy 30% or more. | Matches how a trade promotion calendar is read. |
| Promotion style | Sustained when most promoted days sit in runs of 7 days or more. Otherwise short deals. | Separates multi week promotions from one day offers, which behave differently. |
| New | Under 26 weeks on the range. | Not enough history to estimate level or season. |

## The treatments

The first rule that matches wins, checked in this order: retire review, new item watch, planner owned, automated with exceptions reviewed, fully automated.

| Treatment | Items | Share of volume | What it means |
|---|---|---|---|
| Planner owned | 393 | 19% | The planner owns the forecast, agrees promotions with the account and reviews weekly. |
| Automated, exceptions reviewed | 2,299 | 74% | The statistical forecast runs. The planner sees only items the system flags. |
| Fully automated | 1,087 | 5% | Forecast and replenishment run untouched. |
| New item watch | 117 | 2% | Forecast borrows the shape of similar items until 26 weeks of history exist. Reviewed weekly. |
| Retire review | 139 | 0% | No store sells it. Review for delisting. |

## What goes to Phase 3

Each series carries a method group. The starting methods are a shortlist to test, and the backtest picks the winner. A *backtest* pretends it is a past date, forecasts using only what was known then, and marks the forecast against what really happened.

| Method group | Series | Share of series | Starting methods to test |
|---|---|---|---|
| Steady | 104,280 | 60% | Seasonal naive and exponential smoothing, with calendar and promotion inputs |
| Variable | 21,738 | 12% | Machine learning with calendar and promotion inputs, against exponential smoothing |
| Occasional | 11,814 | 7% | Intermittent demand methods (Croston, SBA, TSB) and min max rules |
| Lumpy | 7,269 | 4% | The same intermittent methods and rules |
| New to the store | 9,325 | 5% | Borrow the shape of similar items |
| Stopped selling | 20,050 | 11% | No forecast |
| Limited data | 119 | under 1% | Simple average until more history exists |

*Seasonal naive* repeats the same week from last year. A *min max rule* orders up to a maximum whenever stock falls to a minimum, which suits items that sell in a few large orders.

History depth sets what is possible. Of the 154,545 active series, 122,525 have two years of usable weeks, 11,860 have one to two years, 10,814 have six to twelve months and 9,346 have under six months.

## Questions for the business

* Which of the 393 planner owned items already have a named planner and a promotion calendar with the account?
* What lies behind the Wednesday and Friday promotions, and are the short deals tied to the retailer's own weekly offers?
* Do short shelf life items (78 among the planner owned list) deserve a treatment of their own, since over supply turns into waste?

## Limits

* The importance ranking uses units, and no price is assumed. A bottle of water and a bottle of olive oil count the same. A planner who ranks by revenue or margin would see a different A list, and the segmentation can be rerun the day a price or margin per item is available.
* The XYZ cut offs are conventions. Weekly demand at item level is smoother than at store level, so item variability is low. More than 80% of A items are steady.
* Seasonality rests on two years of clean data. It can find strong, repeating seasons and cannot tell a mild season from noise.
* One in five active series has under two years of usable history, so its segment can change as history builds.
* The segmentation is a snapshot at 7 August 2017. It should be refreshed every planning cycle.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| The weekly history from Phase 1 | `outputs/item_segments.csv`, one row per item, and `data/processed/segments_series.parquet`, one row per series | Phase 3 picks methods by kind of demand |
| | The five treatments, with the planner owned list of 393 items | Phase 4 ranks the planner queue. Phase 6 builds its review list from it |
| | The labels for importance and variability | Phase 5 sets safety stock factors by steadiness (X, Y, Z) |
