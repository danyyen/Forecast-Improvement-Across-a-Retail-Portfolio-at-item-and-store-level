# Power BI report: data model, pages and how to refresh

The report is a Power BI project (`demand_planning_model.pbip`). The model is in `demand_planning_model.SemanticModel` (TMDL text files) and the pages are in `demand_planning_model.Report` (PBIR text files). Open the `.pbip` in Power BI Desktop (a recent version with the PBIR format enabled).

It answers the eight business questions of the project for senior leaders, planners and supply chain experts. Corporacion Favorita grocery data is read from a manufacturer's seat: the chain is the key account and sales are sell out. Stock, lead times, late deliveries and orders are simulated and marked so on every page.

## A tour of the report

Six pages, read left to right like a story: what will sell, who needs attention, where stock runs short, what could go wrong, what to decide, and how far to trust it. Screenshots are in `report results/`.

### 1. Forecast: what do we expect to sell?

The page for senior leaders. The headline gives the answer in one line: 67.6 million units over the next 12 weeks, 10.9% above last year and 3.8% below the recent run rate. The tiles say how far to trust it: the model has been right on 78.9% of units in the backtest and has leaned 3.2% low. The weekly chart shows a year of sales and then the forecast, and the right chart shows how the forecast compared with what sold at each of 8 past forecast dates. Click a category in the table and the whole page follows.

![Forecast page](report%20results/1_forecast.jpg)

### 2. Planner's item lookup: find any item

The page for planners. Type an item number and see its 12 week forecast and range, how accurate the model has been for it, and the simulated fill rate and stockout chance. Right click an item and choose Drillthrough to open a page for that one item. Hovering over a row shows a small forecast chart.

![Planner item lookup](report%20results/2_planner_item_lookup.jpg)

### 3. Stock and service: where will we run short?

The data holds no stock on hand, so this page is built on a simulation and says so in its headline: 5.2 million units at risk, 92.3% of demand served, 503 items likely to run short. The middle chart shows what a higher service target costs in safety stock. Going from 95% to 99.5% takes it to 2.8 times the stock.

![Stock and service page](report%20results/3_stock_and_service.jpg)

### 4. Scenarios: what could go wrong?

The same 500 simulated futures are run for every scenario, so the scenarios can be compared fairly with each other. The headline finding: a lead time one week longer that nobody tells the order policy about drops the fill rate from 92.4% to 80.7%. If the policy is told, the fill rate holds at 92.4% for 47% more safety stock. Simulated late deliveries cause 46% of the base case loss.

![Scenarios page](report%20results/4_scenarios.jpg)

### 5. S&OP decisions: what should leadership approve?

The five approvals for the cycle, each sized in units and weeks of supply because the data holds no prices. The plan sits 3.8% under recent sales, so the page checks what each option asks of supply: a 99% service target needs 1.8 extra weeks of volume, halving late deliveries only 0.2.

![S&OP decisions page](report%20results/5_sop_decisions.jpg)

### 6. About and data limits: how far to trust it

What is real (sales, forecasts, promotions) and what is simulated (lead times, late deliveries, stock), what the data does not hold (budget, price, capacity, delivery records), and every simulation assumption in one table. A reader who skips every other page should still read this one.

![About and data limits page](report%20results/6_about_and_data_limits.jpg)

## 1. Pages

| Page | Who it is for | What it answers |
|---|---|---|
| 1 Forecast | Senior leaders | What do we expect to sell over the next 12 weeks, with what range, how reliable has the model been, and where is it leaning |
| 2 Planner's Item lookup | Planners | Forecast, range, accuracy, fill rate and stockout risk for any item or category, with a search box for item number |
| 3 Stock and service | Supply planners and leaders | How much demand is at risk, which items run short, and what each service target costs in stock |
| 4 Scenarios | Leaders and supply planners | What happens to fill rate if demand or lead times change and the order policy is, or is not, told |
| 5 S&OP decisions | Leadership meeting | The five approvals, what each asks of supply in weeks of supply, and the cost of each option |
| 6 About and data limits | Everyone | Definitions, what is real and simulated, what the data cannot tell us, the simulation assumptions |
| Item detail (hidden) | Drill through from any item table | One item: forecast with range, backtest by cycle, stock and risk |
| Item tooltip (hidden) | Hover on an item row | A small forecast chart |

## 2. How it is built

* **Data source.** One Power Query parameter, `DataFolder`, holds the folder of CSV files. A function, `fnReadCsv`, reads one file with English (US) number formats. Every table is `fnReadCsv("name.csv")` with its column types set. To move the project, change `DataFolder` only.
* **Date table.** `dim_date` is a calculated table. The fiscal year starts in the Monday week that contains 1 April, and `period` runs 1 to 52, one week per period. Auto date/time should be turned off in Options.
* **Model.** Dimensions filter facts and never the other way. Items sit under families (`dim_family` to `dim_item` to the facts) and weeks under dates (`dim_date` to `dim_week` to the facts), 18 relationships, all many to one and single direction. Tables without a key, such as scenarios and asks, are filtered by their own columns.
* **Measures.** 101 measures in the `_Measures` table, in display folders: 1 Demand and forecast, 2 Supply vs run rate, 3 Inventory and stockout risk, 4 Scenarios and asks, 9 Page text. Page text measures write the headlines and captions, so the words on a page follow the numbers.
* **Pages are generated.** The report pages are text files, written by a script rather than dragged together by hand. Each page has a headline that states the finding, a few tiles, one or two charts and a table, in one colour system: blue for forecast and model, grey for actual sales, orange for risk only, teal for run rate, gold for last year.

## 3. The tables

## 2. The tables

| Table | Rows | What one row is | Used for |
|---|---|---|---|
| `dim_item` | 4,035 | One item, with segment, treatment and lead group | Slicers on every page |
| `dim_family` | 33 | One product category | Slicer, and the link for category tables |
| `dim_week` | 126 | One Monday to Sunday week, history and the 12 forecast weeks | Date axis on every page |
| `fact_history_family_week` | 3,599 | Units sold by category and week | Sales history line |
| `fact_forecast` | 46,308 | Forecast, low and high by item and week | Forecast |
| `fact_item_accuracy` | 3,583 | Backtest error and lean by item | Forecast |
| `fact_forecast_accuracy_by_horizon` | 14 | Accuracy by weeks ahead | Forecast |
| `fact_forecast_value_added` | 60 | Accuracy of each forecasting layer | Forecast and decisions |
| `fact_promo_uplift` | 68 | Promotion lift by group | Forecast and decisions |
| `fact_promo_split_weekly` | 2 | Baseline and promotion effect for weeks 1 and 2 | Forecast and decisions |
| `fact_planner_queue` | 100 | One item on the planner queue | Forecast and decisions |
| `fact_shipment_plan` | 46,308 | Planned shipment, expected stock and stockout chance by item and week | Stock and service |
| `fact_stockout_risk` | 3,859 | Stockout risk and safety stock by item | Stock and service |
| `fact_service_curve` | 9 | Service target against stock | Stock and service |
| `fact_scenarios` | 9 | Fill rate and stock for each scenario | Scenarios |
| `fact_scenarios_by_week` | 108 | Each scenario by week | Scenarios |
| `fact_supply_by_week` | 12 | Plan, orders and recent run rate by week | S&OP decisions |
| `fact_supply_by_family_week` | 396 | The same by category | S&OP decisions |
| `fact_asks` | 18 | Each option under each of the four sized asks | S&OP decisions |
| `fact_option_runs` | 14 | Full result of each option run | S&OP decisions |
| `fact_option_orders_by_week` | 168 | Orders by week for each option | S&OP decisions |
| `fact_calendar_lock` | 3 | Stock saved by a 4, 8 or 12 week lock | S&OP decisions |
| `fact_list_coverage` | 9 | Share of expected lost units each review list covers | S&OP decisions |
| `fact_sim_assumptions` | 12 | Every simulated input, with its meaning | A note on pages 3 to 5 |
| `fact_sensitivity` | 8 | The key results with one simulated input moved at a time | S&OP decisions, robustness |
| `fact_break_even` | 16 | The ratio of extra stock to sales won back for each option | S&OP decisions, decisions |
| `fact_order_lots` | 5 | Stock, fill rate and orders when orders come in whole lots | Stock and service |
| `fact_forecast_scores_scaled` | 25 | Scaled error by kind of demand and method | Forecast |
| `fact_forecast_scores_ranges` | 4 | Width and scores of the planning range for the champion and the benchmark | Forecast |
| `fact_item_horizon_accuracy` | 42,996 | Backtest error by item and weeks ahead (1 to 12), full backtest | Forecast |
| `fact_backtest_by_cycle` | 28,664 | Actual, forecast and error by item for each of 8 forecast dates | Forecast |

## 4. Refreshing for the next cycle

1. Run the forecasting and inventory steps for the new planning date (see `PROJECT_MAP.md`).
2. Run `python -m src.powerbi_export`. It rebuilds the 31 CSV files and checks that every item, category and week in a fact table exists in its dimension table.
3. In Power BI Desktop choose Refresh. Headlines, tiles and charts update. The recommendations text on the S&OP page and the five approvals are written text and need a review each cycle.
4. Scheduled refresh in the Power BI service needs a data gateway and the `DataFolder` path set for it.

If `DataFolder` points to a wrong folder, Power Query reports a file not found error.

## 5. What to know before using the numbers

* **Simulated.** Lead times, late deliveries, starting stock, stock on hand and orders are simulated. Scenarios and options use the same 500 futures per item, so compare them with each other, not with real service levels. The inputs are in `fact_sim_assumptions` and on the About page.
* **Backtest coverage.** The accuracy figures cover 89% of forecast units. 394 forecast items (10.7% of units, mostly items that started selling after May 2016) had too little history to be scored and show "Not scored".
* **Last year comparison.** The report compares the forecast with the same weeks last year for the same 3,859 items in every store (60.9 million units), which gives +10.9%. Other bases give other answers: +13.6% on the same item and store shelves only, and +5.7% against every item sold last year including items no longer forecast (63.9 million units, the figure in the Phase 3 report). Growth against last year also includes new items, which had no sales last year.
* **Two accuracy figures.** 78.9% is the full backtest of 4,035 items and is the figure used in this report. 80.1% in the Phase 3 report is the 650 item comparison sample.
* **Trend window.** The 52 week history window on page 1 follows the data, so it moves with a new planning date. A second planning date has not been tested end to end.
* **Not in the data.** Budget or target, the previous cycle's forecast, price, cost and margin, capacity and delivery records. Asks are sized in units and weeks of supply, not money.
* **Known cosmetic point.** Line charts draw curved lines between weekly points.
