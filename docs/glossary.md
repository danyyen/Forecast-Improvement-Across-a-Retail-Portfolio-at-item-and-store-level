# Glossary

Every technical word used in this project, in plain language, with where the word comes from and where the project uses it. Terms are grouped by topic and follow roughly the order you meet them. Use the headings to jump, or read straight through once to get the vocabulary of demand planning.

Where a word comes from a published method or a common industry practice, the entry says so. Where the project made its own choice, the entry says that instead, and the reason sits in `docs/decision_log.md`.

## The business setting

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Demand planning | Estimating how much of each product customers will want in the coming weeks, so the right amount is made, shipped and stocked | A standard job in any company that makes or sells physical goods | The whole project |
| CPG | Consumer packaged goods: food, drinks, cleaning and personal care products that you buy in a shop | Industry shorthand | The project takes the view of a CPG manufacturer |
| Key account | A large customer that gets its own dedicated team, such as a big supermarket chain | Sales and account management practice | The grocery chain is treated as the manufacturer's key account |
| Sell out | What the shop sells to shoppers. A manufacturer sees this only if the retailer shares its sales data | Industry term, opposite of sell in | The sales data in this project is sell out |
| Sell in | What the manufacturer ships to the shop. It differs from sell out because the shop holds stock | Industry term | Phase 5 turns sell out forecasts into a shipment plan, which is sell in |
| Item | One product, for example one size of one brand of tuna, counted across the whole chain | The data files call it `item_nbr` | Planners own items and talk to the account about them |
| Store | One shop of the chain. There are 54 | The data files call it `store_nbr` | Used with item to make a series |
| Series, shelf | One item in one store, for example item 364606 in store 44. There are 174,595 of them. The reports use the two words for the same thing | Forecasting term for one stream of numbers over time | Computers forecast series because nobody can review 174,595 of them by hand |
| Account | The retailer taken as a whole, all stores added up | Sales practice | Item level results mean one item across the account |
| Unit | One counted sale of an item. It can be a decimal, such as 1.5 kg of cheese | The `unit_sales` column | Every quantity in the project is in units, because the data holds no prices |
| Week | Monday to Sunday | A project choice, because planners decide in weeks. The reasoning is in the Phase 1 section of `docs/decision_log.md` | All history and forecasts are weekly |

## The data and how it is stored

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Favorita data | Daily sales of a large Ecuadorian grocery chain, 2013 to 2017, released publicly for a forecasting competition | Corporación Favorita, the chain, through a public data competition | The only data source. Described in `data description.md` |
| CSV | A plain text table. Any spreadsheet program opens it | Universal format | The raw files and all result tables |
| Parquet | A file format that stores a table column by column and compresses it. The sales file shrinks from 4.7 GB to 347 MB and reads far faster | An open format from the Apache data tools family | `data/interim/` and `data/processed/` |
| DuckDB | A free database engine that runs inside a Python program and answers questions about a Parquet file in seconds | An open source project | Used for every large query |
| Weekly history | The cleaned table with one row per series per week, 27,048,606 rows | Built by this project in Phase 1 | The starting point for every later phase |
| Raw units | Exactly what the data says | The `units_raw` column | Kept beside the cleaned number so no original value is lost |
| Units (cleaned) | Sales the models learn from. Blank when the week is unknown, capped when it was a one off spike | Built in Phase 1 | The `units` column |
| Anomaly log | A list of every change made to the data, with the reason | A project choice, so that every edit can be audited | `outputs/anomaly_log.csv` and `outputs/feed_gap_log.csv` |

## Counting and cleaning

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Unknown week | A week where sales are missing because the store was shut, or the data lost the item, so nobody knows what really sold. It is never counted as zero | A project rule from Phase 1 | Blank `units`, plus a flag saying why |
| True zero | A week with no sale in a store that was open and an item that was on the range | A project definition. 10.2% of usable weeks are true zeros | Counted as zero demand |
| Feed gap | A block of weeks in which many established items vanish from the data across all stores | Found in Phase 1: four gaps before June 2015 | Those weeks are marked unknown |
| Clean window | The stretch of history where the data is complete: 8 June 2015 to the week of 7 August 2017, 114 weeks | A project choice from the feed gap finding | Models and promotion studies learn only from this window |
| Spike | A week with an absurd value, such as 45,202 units for an item that sells about 400 | Found in Phase 1, mostly the week of the April 2016 earthquake | Capped at the item's normal busy week. The rule is in the Phase 1 report |
| Outlier | A value far from the rest. A spike is one kind | Statistics | The anomaly log |
| Return | A negative sales line, a customer bringing a product back | The data files | Kept in its own column, so demand means gross sales |
| Index (seasonal index) | A week's sales compared with a normal week, where 100 is normal. An index of 126 is 26% above | Common practice in retail analysis | Used in Phase 1 to describe Christmas and month starts |
| Pay cycle | The rise in sales in the first days of the month, when people are paid | Seen in the data. The Phase 1 report shows the first five days of a month running 8% to 21% above an average day | A calendar input to the models |

## Describing items

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| ABC | Ranks items by yearly units, and adds them up from the top. A is the first 80% of units, B the next 15%, C the last 5% | The Pareto principle, the idea that a small share of items carries most of the volume. Used for decades in inventory management | `abc` column in `outputs/item_segments.csv` |
| XYZ | Sorts items by how steady their sales are, using the coefficient of variation. X is steady, Y is in between, Z is erratic | Extends ABC. The usual cut offs (0.5 and 1.0) are kept | `xyz` column |
| CV (coefficient of variation) | The typical weekly swing divided by the average weekly sales. Two items can both sell 100 a week, one steadily and one in jumps. CV shows the difference | Basic statistics | Drives XYZ |
| Steady, variable, occasional, lumpy | The four kinds of demand. Steady sells nearly every week in similar amounts. Variable sells nearly every week in swinging amounts. Occasional skips many weeks in similar amounts. Lumpy skips many weeks and swings when it sells | A standard classification of demand patterns used in forecasting research. The cut offs are the standard ones and were not tuned to this data | Decides which forecast method fits |
| Intermittent demand | Demand that has many zero weeks | Forecasting research term | Occasional and lumpy items |
| Seasonality | A pattern that repeats each year, such as December peaks | Forecasting term | Phase 2 marks items as strongly seasonal or not |
| Treatment | The planning rule that says who owns an item's forecast. There are five: Retire review, New item watch, Planner owned, Automated with exceptions reviewed, and Fully automated | Built in Phase 2, borrowing the idea of sorting patients as they arrive | `treatment` column |
| New, established, stopped | An item is new under 26 weeks on the range, established from 26 weeks, and stopped after 8 weeks with no sale | Project choices. Half a year is the shortest time in which a level can be estimated | Phase 2 |
| Run rate | Average weekly sales over a recent stretch. The project uses the last 12 complete weeks | Common planning term | Phase 6 compares the forecast with it |

## Scoring a forecast

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Forecast | A guess about future sales, with a low and high end around it | Forecasting | Every phase from 3 on |
| WAPE | Weighted absolute percentage error: add up every miss in units and divide by total units sold. A 33% WAPE means the forecast was off by 33 units for every 100 sold | A common error measure in retail and supply chain planning | The project's main score. The choice is explained in D30 |
| MAPE | Mean absolute percentage error: each week's miss as a share of that week's own sales, then averaged. It breaks on zero weeks and treats a miss on a 2 unit sale like a miss on a 1,000 unit sale | A long standing measure in forecasting textbooks | Tried and set aside |
| Accuracy | 100% minus WAPE. A WAPE of 20% is 80% accurate | A convention planners use to speak of a score as "good" when higher | Quoted beside the error |
| Scaled error (MASE) | Mean absolute scaled error. Each miss is divided by how much that same series usually moves from one week to the next, so 1.0 means a miss as large as a typical week to week move. It gives a slow seller the same say as a big seller | Proposed by Rob Hyndman and Anne Koehler in 2006 | `outputs/profile/forecast_scores_scaled.csv` |
| Bias, lean | Whether the forecast sits above or below what sold, on average. Low every week builds stockouts, and high every week builds excess stock | Forecasting. The project says "lean" because it reads more easily | Shown beside every error, and a method that leans 5% or more one way cannot win |
| Backtest | Pretend it is a past date, forecast the next 12 weeks using only what was known then, and mark the forecast against what really happened | Standard practice, also called rolling origin evaluation | Eight past dates between 31 October 2016 and 15 May 2017 |
| Benchmark | A simple method the real model has to beat | Forecasting practice | The 13 week average with calendar adjustment |
| Champion | The method chosen after the backtest | Forecasting practice | The machine learning model with the promotion plan |
| Planning level | Whether you plan one item in one store (store level) or one item across all stores (item level). Stores average each other out, so item level errors are smaller | Planning practice | Item level is the planning number |
| Forecast range | The low and high end around a forecast, built from how far past forecasts of the same kind missed | Prediction intervals. Built empirically here | Phase 3. The range aimed at 80% and held 82% |
| Interval score | Scores a range by adding its width to a penalty for every outcome that lands outside it, so a range cannot win by being very wide. Lower is better | Standard way to score prediction intervals, from Gneiting and Raftery, 2007 | `outputs/profile/forecast_scores_ranges.csv` |
| Quantile loss, pinball loss | Scores a forecast of a percentile. An outcome above the forecast costs the percentile per unit, below it costs one minus the percentile. The low and high ends of the range are scored as the 10th and 90th percentile | Standard loss for quantile forecasts | Same file |

## Forecasting methods

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Naive forecast | Repeat last week, or the same week last year | The simplest possible forecast | The first rungs of the method ladder |
| Moving average | The average of the last N weeks. The project uses 13 | Classical method | The benchmark. With a calendar adjustment it is the one to beat |
| Calendar adjustment | Take out the effect of paydays and holidays, forecast, then put it back | A project method built from the chain's own history | Part of the benchmark and the machine learning model |
| Exponential smoothing, ETS | A weighted average that gives recent weeks more weight, optionally with a trend | Developed in the 1950s. Holt added trend in 1957 | Tested, lost to the plain average |
| Theta | A method that combines a long term line with a short term wiggle | Published by Assimakopoulos and Nikolopoulos in 2000 | Tested |
| ARIMA | A statistical model of how weeks relate to the weeks before them | Box and Jenkins, 1970 | Tested on a slice only, because it takes 430 seconds per 1,000 series |
| Croston | A method for slow sellers that forecasts how often it sells and how much | J. D. Croston, 1972 | Tested. It scored 36.0% error against 36.5% for the benchmark, well behind machine learning at 33.0% |
| Holt Winters | Smoothing with a trend and a yearly season | Holt 1957, Winters 1960 | Tested on a slice. It needs two full years of history |
| Machine learning model | One model that learns from every series at once, using recent sales, last year's weeks, store, category, calendar and promotion plan | Gradient boosting, by Jerome Friedman in 2001 | The champion. The code uses the open source LightGBM library first released by Microsoft, and XGBoost as a check |
| Global model | A single model trained on all series, as opposed to one model per series | Forecasting research | Most of the machine learning gain comes from learning across series |
| Forecast value added (FVA) | How many accuracy points each layer of the forecasting setup adds over the layer before | Popularised by the forecasting practitioner Michael Gilliland | Phase 4 |

## Promotions

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Promotion | A temporary offer on an item in a store | The `onpromotion` flag in the data. It says whether, and holds no price | Phase 4 |
| Baseline | What a shelf would sell without a promotion. It cannot be seen, so it is estimated | Promotion analytics | Phase 4 |
| Lift, uplift | How far a promoted week sits above the baseline. A lift of 57% means 157 units where the baseline is 100 | Promotion analytics | Phase 4 |
| Promotion effect | The extra units a promotion adds. Baseline plus promotion effect equals the forecast | Promotion analytics | The split of weeks 1 and 2 |
| Light week, heavy week | A week with 1 to 3 promoted days, or 4 to 7 | A project choice (D32) | Phase 4 |
| Daily seller | A shelf that sells on 6 or 7 days of the week in at least 85% of its weeks. Its lift is closest to a real change in demand | A project choice (D34) | The headline lift of 57% is for daily sellers |
| Regression | A method that separates a shelf's own level, the week's shared mood and the promotion's lift | Standard statistics | How lift is measured |
| Counterfactual | A "what would have happened if" run. Here, the forecast run again with the promotion plan removed | Causal analysis | The split into baseline and promotion effect |

## Planner work

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Planner queue | The ranked list of items a planner should check first | Exception management, a planning practice | Phase 4. 100 items for the next two weeks |
| Units at stake | An item's largest exposure in units across five checks, so no unit is counted twice | A project choice (D38) | Ranks the queue |
| Override | A planner changing the forecast by hand | Planning practice | The adjustment log and the simulation |
| Adjustment log | A table a planning tool writes each time a forecast is changed: who, what, when, why | Planning practice | `docs/adjustment_log.md`. Empty here, because the data holds no overrides |
| Hit rate | The share of overrides that moved the forecast toward what sold | Used with forecast value added | Break even in Phase 4 |
| Break even hit rate | How often an override must be right before it improves accuracy. For a 20% change in promoted weeks 1 and 2 it is 73% | Calculated in Phase 4 | Simulated, since no overrides exist |

## Inventory

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Stock on hand | What is physically in the back room and on the shelf | Inventory | Not in the data, so it is simulated |
| Safety stock | Extra stock held on top of the forecast so a busy week does not empty the shelf | Standard inventory theory | Phase 5 |
| Lead time | Weeks between placing an order and having the stock | Standard inventory term | Simulated: 1 week for fresh, 2 for shelf stable, 4 for non food |
| Replenishment window | Lead time plus the week between orders. Stock must cover demand over all of it | Standard inventory term | Safety stock is sized to the window |
| Service target (cycle service) | The chance of getting through a replenishment window without running out. 95% means 19 windows in 20 | Standard inventory term | Phase 6 keeps 95% for every item |
| Fill rate | The share of demanded units that were available. A fill rate of 92.4% means 7.6 units in every 100 were lost | Standard inventory term | The main result of the simulations |
| Stockout | A moment when an item is not available | Inventory | Phase 5 |
| Lost units, lost sales | Demand that stock could not meet. The customer leaves, so it is gone | Retail assumption | Counted, never recovered |
| Weeks of cover | Stock divided by a week of average demand | Inventory | The unit for stock, because there are no prices |
| Order up to policy | Each week, order enough to bring stock plus orders on the way back up to a target | A classic policy, also called base stock | The ordering rule in the simulation |
| Order lot, minimum order | Orders that must be a whole number of cases or pallets, or at least a minimum size. The data holds no pack sizes, so the project sets a lot as a number of weeks of the item's average forecast | Common supply chain practice | `src/order_rules.py` |
| Simulation | Playing the next 12 weeks many times with random demand and random delays, then averaging | Monte Carlo method | 500 futures per item |
| `sim_` | The prefix on any value that is simulated and not real | A project rule so a simulated input is never mistaken for data | `outputs/inventory/sim_assumptions.csv` |
| Upper bound | The best result a what if could give, because it assumes everything goes to plan | Analysis practice | The calendar results |
| Sensitivity analysis | Changing one input at a time, within a sensible range, to see whether a conclusion survives | Standard analysis practice | `src/sop_sensitivity.py` |
| Break even ratio | The ratio of extra stock held on average over the 12 weeks to sales won back. An option pays when the value of a lost unit divided by the cost of holding a unit for the period is above this ratio. It is a trade off in units until finance supplies the value and the cost, and it is a ceiling over a longer view. The project assumes no prices | Built here from option runs | `outputs/sop/break_even_ratios.csv` |

## S&OP and decisions

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| S&OP | Sales and operations planning: a monthly cycle in which demand and supply plans are reconciled and leadership decides | Developed in manufacturing companies in the 1980s | Phase 6 |
| Pre S&OP | The meeting before the executive meeting, where gaps are closed and options are sized | S&OP practice | `docs/sop_framework.md` |
| Ask | One decision put to leadership, with options, a recommendation and an owner | A project term | The five asks of the memo |
| Supply requirement | What supply must deliver for a plan to hold. It is not capacity | A project choice (D45), since the data holds no capacity | `outputs/sop/` |
| Weeks of supply | One week of the recent run rate, 5.86 million units | A project unit | Sizes asks without a capacity figure |
| Exception check | A weekly look at what moved outside normal, between monthly meetings | Planning practice | Ask 5 |

## Power BI

| Term | Plain meaning | Where it comes from | Where the project uses it |
|---|---|---|---|
| Power BI | Microsoft's tool for building dashboards from tables | Microsoft | Phase 7 |
| Star schema | A data layout with small tables that describe things (items, categories, weeks) around bigger tables of numbers | Ralph Kimball's data warehouse method | `powerbi/data/` |
| Dimension, fact table | A dimension describes things. A fact table holds the numbers | Same method | `dim_` and `fact_` files |
| Relationship | A link between two tables on a shared column | Power BI | Listed in `powerbi/README.md` |
| Measure | A calculation such as total forecast units, which responds to whatever the viewer has selected | Power BI | `powerbi/README.md` |
| DAX | The formula language of Power BI, short for Data Analysis Expressions | Microsoft | The measures |
| Slicer | A control on a page that filters everything, such as a category picker | Power BI | Every page |
