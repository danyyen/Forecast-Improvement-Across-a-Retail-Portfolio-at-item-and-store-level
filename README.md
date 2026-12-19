# Demand planning and replenishment for a grocery chain

Five years of daily sales for 54 stores and about 4,000 items, turned into a weekly demand history a planner can trust, then into forecasts, promotion analysis, inventory recommendations and an S&OP decision pack. The view is a CPG manufacturer's: the chain is a key account and its sales are customer sell out. The business wants enough products available for shoppers, while avoiding unnecessary stock. This project helps answer:
How much will customers buy, how uncertain is that estimate, and what should the business do about it?

The work follows the order a planning team/data science supply chain analytics team would use. Check what the history can support, segment the range, forecast with simple methods first, bring in machine learning only where it improves a decision, and turn the forecast into stock and service level choices that leadership can approve.

As a consultant, this helps demand planners identify exceptions, help data scientists understand model performance, help supply teams translate demand into requirements, and help leaders understand the choices.

## Recommendations and results

Five approvals for the S&OP cycle starting 14 August 2017, ranked. Together asks 1 to 4 lift the simulated share of demand filled from 92.4% to 94.0%, with orders 5.4% under the recent run rate and a busiest week 7.7% above it.

| # | Recommendation | Result that supports it | Owner |
|---|---|---|---|
| 1 | Keep a 95% service target for every item | 99% holds 2.1 times the safety stock (13.3 million against 6.3 million units) to win back 4.2 points of demand | Demand planning lead |
| 2 | Share delivery records, halve late deliveries, pass lead time changes to the order policy at once | Halving late deliveries is worth 2.0 million units of stock. A lead time 1 week longer loses 19.3% of demand if the policy is not told, 7.6% if it is | Supply planning lead, logistics |
| 3 | Lock the promotion calendar 8 weeks ahead, 4 weeks at the least | Lean on promoted weeks 3 to 12 falls from 17% low to 10% low. A 4 week lock frees about 0.5 million units of safety stock | Sales and key account |
| 4 | Review one weekly list of 130 items and log every override | Covers 21% of expected lost units, against 12% for the planner queue alone | Demand planning lead |
| 5 | Check demand every week and act within 1 to 2 weeks on a 20% rise | Each week of delay costs about half a point of demand | Demand and supply planning |

The full memo is `reports/phase6_sop_decision_memo.md`. The 6 slide version is `reports/case_study/demand_planning_case_study.pptx`.

## The report leaders and planners use

The results are also built as a six page Power BI report, written for senior leaders, planners and supply chain experts. Each page opens with a headline that states its finding, and every simulated figure is marked as simulated.

![Forecast page: 67.6 million units over the next 12 weeks, with accuracy and bias](powerbi/report%20results/1_forecast.jpg)

*Page 1, for leaders: what we expect to sell, how far to trust it, and where it leans.*

![S&OP decisions page: five approvals sized in weeks of supply](powerbi/report%20results/5_sop_decisions.jpg)

*Page 5, for the S&OP meeting: the five approvals and what each asks of supply.*

The other pages cover a planner's item lookup, stock and service, scenarios, and an About page that separates what is real from what is simulated. A page by page tour is in `powerbi/README.md`.

## Proof and evidence

Every one of the eight business questions has a folder in `reports/proof_by_question/` with its charts in reading order and a page that states the answer and its limits.

| Business question | Answer in one line | Proof |
|---|---|---|
| What should we sell over the next 4 to 12 weeks? | 67.6 million units over 12 weeks, each item with a range that held 82% of the time against a target of 80% | `Q1_what_will_we_sell_next_12_weeks/` |
| Which items are consistently underforecast? | 120 items lean low, and promoted weeks beyond week 2 are forecast 17% low | `Q2_which_items_are_underforecast/` |
| How much extra demand do promotions create? | About 57% in a heavy week and 15% in a light week on daily sellers | `Q3_how_much_extra_demand_do_promotions_create/` |
| Which items need a planner? | A ranked queue of 100 items holds 36% of the units at stake | `Q4_which_items_need_a_planner/` |
| Where will we run out of stock? | 7.6% of demand is lost in the base case, from week 3, mostly on variable and lumpy items | `Q5_where_will_we_run_out_of_stock/` |
| How much safety stock should we carry? | 1.2 weeks of cover for a 95% target, 2.1 times that for 99% | `Q6_how_much_safety_stock/` |
| What if demand rises 20% or lead times lengthen? | 13.6% lost if nobody notices a rise. 31.7% lost if a lead time 2 weeks longer is not planned for | `Q7_what_if_demand_rises_or_lead_times_lengthen/` |
| What should leadership approve this cycle? | The five asks above | `Q8_what_should_leadership_approve/` |

## How good is the forecast

Adding the stores up, the forecast for one item is about 80% accurate. It is off by about 20 units in every 100 sold, which is 15% better than the best simple method (a 13 week average with a calendar adjustment). For one item in one store it is about 67% accurate, because a single shop's week is mostly luck or requires additional data at customer purchase and demograph level.

*Example.* Store A is forecast to sell 6 and sells 4. Store B is forecast to sell 6 and sells 8. Each store misses by 2. Added together the forecast is 12 and sales are 12, so the miss for the item is zero. A manufacturer plans an item across the whole account, so the item level score is the one that matters.

| Measure | Result | What it means |
|---|---|---|
| Error, one item across the account | 19.9% (80% accurate) | Off by about 20 units for every 100 sold |
| Error, one item in one store | 33.0% (67% accurate) | The same forecast at the harder level, where luck dominates |
| Best simple method | 23.5% at item level | The machine learning forecast has 15% less error |
| Lean | About 3% low | The forecast runs slightly under what sold, so busy items get extra protection |
| Range | 82% of outcomes inside a range aimed at 80% | The low and high ends can be trusted to mean what they say |
| Weak spot | Lumpy items miss by 92% at store level | Products that sell in a few big orders a year need a stocking rule |

The full explanation, with the methods tried, is in `reports/phase3_forecasting.md`.

## Why it matters

* Simulated late deliveries cause 46% of the lost sales. The same stock loses 7.6% as simulated and 4.1% with none late, so a higher service target buys stock against a problem that delivery addresses more directly.
* The forecast sees promotions only 2 weeks ahead. Promoted weeks after week 2 hold 34% of the units and are forecast 17% low.
* A lead time change that never reaches the order policy is the costliest event tested.
* The demand plan sits 3.8% under the last 12 weeks of sales, so the demand review has a question to settle before supply plans to it.

## Methodology

| Phase | What it did |
|---|---|
| 1. Data | Added daily sales into Monday to Sunday weeks, kept blanks as missing and not zero, flagged spikes, returns and feed gaps |
| 2. Segmentation | ABC, XYZ, kind of demand and season, which set who owns each number |
| 3. Forecasting | A simple 13 week average as the benchmark against machine learning, scored on 8 past dates, with ranges from past misses |
| 4. Promotions | Lift measured with a shelf regression and checked a second way, a split of weeks 1 and 2, forecast value added by layer, a planner queue |
| 5. Inventory | Safety stock from past forecast misses, then 500 simulated futures for 3,859 items under a weekly order up to policy, and seven scenarios |
| 6. S&OP | Demand and supply reconciled against the recent run rate, five options sized on the same futures, a decision memo |
| 7. Power BI | A six page report on a tidy semantic model with 101 measures, a page by page tour in `powerbi/README.md` |

Every choice, with the options set aside and the reason, is in `docs/decision_log.md`.

## Data used

* Favorita grocery chain, Ecuador: about 125.5 million daily sales rows from 54 stores and about 4,000 items, January 2013 to August 2017, plus stores, items, holidays, oil prices and transactions.
* The clean window is 8 June 2015 to the week of 7 August 2017, 114 weeks.
* The forecast covers the 12 weeks from 14 August 2017, 3,859 items and 148,677 store and item series.
* The backtest holds 650 items, 25,426 series and 2.3 million forecast weeks scored at 8 past dates.
* The data is seen from a manufacturer's seat. The chain is a key account and its sales are customer sell out.

## How robust are the recommendations

The supply side rests on simulated inputs, so each was moved in turn and the key options rerun on the same futures (`outputs/sop/sensitivity_summary.csv`, chart `p6_11`). Eight settings were tested: late deliveries at half, 1.5 times and twice the simulated rate, lead times one week shorter and longer, and starting stock at half and 1.5 times.

* **What held in every setting:** a 99% target cost more stock per unit of sales won back than a 97% target, and 97% more than 95%. The planner queue covered 11% to 12% of expected lost units, and adding the top 50 stockout items took it to 20% to 22%. A 20% demand rise that nobody notices lost more than one noticed after a week.
* **What moved:** the level. The loss at a 95% target ran from 6.0% to 10.7%, and the share of lost sales caused by late deliveries from 31% to 61%.
* **What it means:** the order of the recommendations is sturdy and the size of each benefit depends on real delivery records and lead times.

Two further checks sit beside it. Each trade off is stated as a break even ratio with no price assumed (`outputs/sop/break_even_ratios.csv`), so finance can set it against its own figures. A 99% target, for example, holds 1.8 units of stock, counted as stock held on average over the 12 weeks, for each unit of sales won back. The ratios are trade offs in units and are not profit thresholds until finance supplies margin and holding cost. Ordering in whole lots instead of any size raises stock held, because a lot acts like extra safety stock (`outputs/inventory/order_lot_test.csv`). Every limit, with its size and the record that would remove it, is in `docs/limitations_register.md`.

## Assumptions and limitations

* Lead times (1, 2 and 4 weeks by range), late deliveries (10%, 20% and 30% of orders) and starting stock are simulated. Every such column starts with `sim_` and the list is in `outputs/inventory/sim_assumptions.csv`. Levels move with these inputs, and comparisons between options hold more firmly.
* Planner override hit rates are simulated, because no override record exists.
* The data holds no prices, costs or capacity. Results are in units, weeks of cover and points of demand, and supply is shown as a requirement.
* Calendar results are upper bounds, because the backtest promotions ran exactly as agreed.
* Stock is treated as one pool per item and lost demand is never recovered.
* Produce, deli and a few small categories have no clean read of promotion lift, and the lift on slower shelves includes stocking effects.
* On scaled error the machine learning champion does not beat simple slow seller methods for occasional and lumpy series (13% of series, about 3% of units). It stays the engine for the rest, and the change for those series is untested.
* The full list, with sizes, is in `docs/limitations_register.md`.

## Future work with more resources

* Real delivery records and lead times by supplier, which would replace the input that moves the results most.
* Stock on hand and weekly supply capacity, to turn requirements into shortages and settle the stocking question for slower shelves.
* Prices and holding cost, to price the 4 points of demand and test class service targets against one flat target.
* A planner override log, to replace the simulated hit rates with real ones.
* A record of how often promotions change after they are agreed, to set the calendar lock.
* A staged build for lead time changes, and store level shortages.
* Pack sizes and minimum orders, to replace the lot sizes set in weeks of forecast.
* A new backtest of slow seller methods for occasional and lumpy series.

## The eight questions


| Business question | Evidence |
|---|---|
| What should we sell over the next 4 to 12 weeks? | Store and item forecasts with uncertainty ranges |
| Which items are consistently underforecast? | WAPE and bias by segment |
| How much extra demand do promotions create? | Baseline against promoted demand |
| Which items need a planner? | Exception queue |
| Where will we run out of stock? | Projected inventory and stockout risk |
| How much safety stock should we carry? | Service level against inventory investment |
| What if demand rises 20% or lead times lengthen? | Scenario runs |
| What should leadership approve this cycle? | Decision memo with quantified trade offs |

## Where it stands

| Phase | Status |
|---|---|
| 1. Data understanding and weekly demand history | Done. See `reports/phase1_data_understanding.md` |
| 2. Demand segmentation (ABC, XYZ, intermittency, seasonality) | Done. See `reports/phase2_segmentation.md` |
| 3. Statistical and machine learning forecasting with rolling backtests | Done. See `reports/phase3_forecasting.md` |
| 4. Promotion uplift, forecast value added and the planner queue | Done. See `reports/phase4_promotions.md` |
| 5. Inventory, replenishment and service level scenarios | Done. See `reports/phase5_inventory.md` |
| 6. S&OP framework and decision memo | Done. See `reports/phase6_sop_decision_memo.md` and `docs/sop_framework.md` |
| 7. Power BI report (model, 101 measures, six pages) | Done. Open `powerbi/demand_planning_model.pbip`. See `powerbi/README.md` for the tour |
| 8. Case study and README | Done. See `reports/case_study/demand_planning_case_study.pptx` (6 slides) and the sections at the top of this file |

## Where to see the proof for each question

| Business question | Where the answer sits | Charts |
|---|---|---|
| What should we sell over the next 4 to 12 weeks? | `reports/phase3_forecasting.md`, `reports/phase4_promotions.md` | `p3_09`, `p3_11`, `p3_08`, `p4_05` |
| Which items are consistently underforecast? | `reports/phase3_forecasting.md`, `reports/phase4_promotions.md` | `p3_10`, `p4_09`, `p4_10` |
| How much extra demand do promotions create? | `reports/phase4_promotions.md` | `p4_01` to `p4_06` |
| Which items need a planner? | `reports/phase4_promotions.md` | `p4_12`, `p4_13`, `p5_08` |
| Where will we run out of stock? | `reports/phase5_inventory.md` | `p5_05` to `p5_09` |
| How much safety stock should we carry? | `reports/phase5_inventory.md` | `p5_01` to `p5_04` |
| What if demand rises 20% or lead times lengthen? | `reports/phase5_inventory.md` | `p5_10`, `p5_11`, `p5_12` |
| What should leadership approve this cycle? | `reports/phase6_sop_decision_memo.md` | `p6_01` to `p6_10` |

All charts are in `reports/figures/`. The proof for each question is also collected, one folder per question with its charts and a plain answer page, in `reports/proof_by_question/`.

## New to the project

Start with `docs/plain_guide_phases_1_to_3.md`. It explains phases 1 to 3 step by step in plain words, with real rows from the data, how each file is used and how every piece feeds the next. Phase 4 has its own guide in `docs/plain_guide_phase_4.md`, with the reason behind each decision and a plain reading of every chart. Phases 5, 6 and 7 are in `docs/plain_guide_phases_5_to_7.md`. Every technical word is explained in `docs/glossary.md`, and `docs/how_the_phases_connect.md` shows how the phases link. `PROJECT_MAP.md` explains every folder.

## The data and the series at a glance

`reports/data_profile_and_scope.md` answers the questions a reviewer asks first: how many missing values, duplicates and outliers, which dates, stores, items and series are used, and which kind of series gets which forecast. The tables are in `outputs/profile/` and load straight into Power BI.

## What phase 1 found

* A quarter of the range disappears from the sales data on four occasions before June 2015. Those weeks are treated as unknown, not as zero demand.
* Last year's 9% volume growth came entirely from new items and new stores. The original range sold 2.4% less.
* Six stores were dark for 3 to 15 weeks.
* The promotion flag exists only from April 2014.
* Demand has a weekly, monthly and yearly rhythm, and school supplies follow two different calendars on the coast and in the highlands.

## What phase 2 found

* 393 items (10% of the range) need a planner and carry 19% of volume. 74% of volume runs on automation with exceptions reviewed.
* 72% of series sell steadily and carry 85% of volume. Occasional and lumpy series are 13% of series and 3% of volume.
* Few items have a season that repeats, and two thirds of those peak in December.
* Promotions come as multi week runs and short deals, and cluster on Wednesdays and Fridays.

## What phase 3 found

* A plain 13 week average (36.5% error for one item in one store) beats same week last year (46.6%) and the statistical models. ARIMA takes 39 times longer than exponential smoothing and only matches an average.
* Machine learning cuts the error to 33.0%, and at item level from 23.5% to 19.9%. It wins at every one of eight past forecast dates, and most of the gain comes from learning across all series at once.
* Steady items, 87% of volume, miss by 29%. Lumpy items miss by about as much as they sell and need stocking rules.
* The planning range held 82% of outcomes against a target of 80%, on dates it had not seen. A strict repeat that used only outcomes known on each date gave the same 82%.

## What phase 6 found

* Five approvals for the cycle: keep a 95% service target, put delivery and lead time changes on a standing footing, lock the promotion calendar 8 weeks ahead, review one weekly list of 130 items, and check demand every week.
* A 99% target holds 2.1 times the safety stock of 95% to win back 4.2 points of sales. Halving late deliveries is worth 2.0 million units of stock.
* The demand plan sits 4% under the last 12 weeks of sales, and each week of delay in noticing a 20% rise costs about half a point of sales.
* Supply is shown as a requirement against the recent run rate, because the data holds no capacity.

Details, charts and the questions I would take to the business are in the phase 1, 2 and 3 reports. Each rule that changes a number is explained in `docs/decision_log.md`, and the rules every chart follows are in `docs/chart_style_guide.md`.

## Layout

    data/            raw files (not tracked), Parquet copies and the weekly history (rebuilt by the scripts)
    src/             pipeline code
    tests/           checks run against small datasets where the right answer is known
    walkthroughs/    step by step scripts that ask a question, show the query and draw the chart
    reports/         written findings and figures, proof_by_question/ (charts for each question), case_study/ (6 slide deck)
    powerbi/         Power BI project (.pbip), its tables (data/), screenshots (report results/) and the page generator
    docs/            decision log and chart style guide
    .github/         checks that run on every push (tests, repository checks) and the release workflow
    outputs/         audit logs of every adjustment to the data

## How changes are checked

Every push and pull request runs the tests and a set of repository checks on GitHub Actions, and a tagged version is packaged as a release. The flow, what it leaves out on purpose and how to extend it are in `docs/ci_cd.md`.

## Running it

    pip install -r requirements.txt
    python -m src.ingest
    python -m src.build_weekly
    python -m src.segment
    python -m src.backtest simple
    python -m src.backtest stats
    python -m src.backtest ml
    python -m src.backtest heavy
    python -m src.champions
    python -m src.forecast_next
    python -m src.data_profile
    python -m src.metric_check
    python -m src.backtest_full
    python -m src.promo_uplift
    python -m src.promo_split
    python -m src.forecast_value
    python -m src.plan_visibility
    python -m src.planner_queue
    python -m src.adjustment_log
    python -m src.planner_sim
    python -m src.safety_stock
    python -m src.calendar_value
    python -m src.inventory_sim
    python -m src.sop_options
    python -m src.sop_sensitivity
    python -m src.sop_breakeven
    python -m src.order_rules
    python -m src.forecast_scores
    python -m src.powerbi_export
    python -m src.proof_pack
    python reports/case_study/build_deck.py
    python -m pytest

`walkthroughs/01_data_understanding.py` is written in cells. In VS Code, open it and run one cell at a time to see each query and chart.

## Conventions

* Weeks run Monday to Sunday. The last full week of history starts on 7 August 2017 and is the forecast origin.
* A week with no sales is zero only when the store was reporting and the item was on the range. Otherwise it is missing.
* Raw numbers are never overwritten. Each adjustment adds a flag and keeps the original beside the cleaned value.
* Inventory, supplier lead times and costs are not in the data. Anything simulated carries a `sim_` prefix and lives in its own table.
* Forecasts use only what was known at each forecast origin. Backtests roll forward in time and never train on the period they score.
