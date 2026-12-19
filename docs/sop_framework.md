# The S&OP framework behind the decision memo

**Who this is for.** Leaders and planners who want to see how the project's results would run inside a monthly planning cycle. **What to read first.** `reports/phase6_sop_decision_memo.md`, which holds the five asks this cycle is built to decide. **Terms.** S&OP, run rate and the other technical words are explained in `docs/glossary.md`. S&OP stands for sales and operations planning, a monthly cycle in which demand and supply plans are reconciled and leadership decides.

This page describes how the project's outputs feed a monthly sales and operations planning cycle. The step timings, thresholds and roles are proposed settings for a planning team to adjust. They are not measured from the data, and each one is marked as a setting where it appears.

The memo itself is in `reports/phase6_sop_decision_memo.md`. The cycle picture is `reports/figures/p6_09_sop_cycle.png`.

## The cycle

One monthly cycle, with a weekly exception check between meetings.

| Step | When | What it looks at | Fed by |
|---|---|---|---|
| 1. Product review | Week 1 | New and retiring items, range changes | Phase 2 planning treatments, `outputs/item_segments.csv` |
| 2. Demand review | Week 2 | Forecast and range, promotion calendar, planner queue, override log | Phase 3 forecast, Phase 4 queue and adjustment log |
| 3. Supply review | Week 3 | Supply needed against the recent run rate, delivery reliability, lead times | Phase 5 shipment plan, `outputs/sop/supply_requirement_by_week.csv` |
| 4. Pre S&OP | Week 3 | Close gaps, size each option in units, draft the recommendation | `outputs/sop/ask_summary.csv` |
| 5. Executive S&OP | Week 4 | Decide, name owners, record the decision | The decision memo |
| Weekly check | Every week | Planner queue, stockout list, forecast lean, demand running over forecast, lead time changes | Phase 4 queue, Phase 5 stockout list |

## Who does what

Roles are generic, because the project does not know the organisation.

| Role | Owns | Brings to the cycle |
|---|---|---|
| Demand planning lead | The consensus demand plan, the planner queue, the override log | Forecast, range, lean by category, override hit rates |
| Supply planning lead | The supply plan and the order policy | Supply needed against the recent run rate, lead times, delivery reliability |
| Logistics and customer service | Delivery performance and the account's orders | On time in full records by supplier |
| Sales and key account | The promotion calendar agreed with the account | Promotions by week and the lock date |
| Finance | Prices, margins, holding cost | The price test that this project could not run |
| Executive sponsor | The decisions | Approval of the asks and their owners |

## What each step produces

1. **Product review.** A list of items to add to or remove from the planning scope. New items sit on the watch treatment until they have enough weeks of clean history.
2. **Demand review.** A consensus demand plan. The champion forecast is the starting point and the planning range sits beside it. Overrides are made only through the adjustment log with a reason code (`docs/adjustment_log.md`). The review reads the plan against recent sales by category (`p6_02`) and asks why it differs.
3. **Supply review.** The supply each option needs, against the recent run rate, and the real ceiling when the business supplies it. Delivery reliability and lead time changes are read here, and a changed lead time goes to the order policy in the same week.
4. **Pre S&OP.** Gaps between the demand plan and supply are closed or escalated. Each option is sized in units and weeks of supply with a recommendation, an owner and what would change it.
5. **Executive S&OP.** Decisions are taken, owners named and the outcome recorded. The next cycle opens by reading what was decided against what happened.

## The weekly exception check

A monthly cycle notices a demand rise after up to 4 weeks. The simulation puts the cost of each week of delay at about half a point of demand (`p6_08`), so a weekly check sits between meetings. It reads five things.

| Check | Source | Proposed trigger (a setting) |
|---|---|---|
| Planner queue | `outputs/planner/planner_queue_next2weeks.csv` | Every item on the list reviewed |
| Stockout list | `outputs/inventory/stockout_risk_by_item.csv` | The top 50 by expected lost units reviewed |
| Forecast lean | Phase 3 item accuracy list | An item forecast more than 5% low on a consistent basis |
| Demand over forecast | Weekly sales against forecast | Two weeks of sales 20% above forecast on an item or category |
| Lead times | Supplier records | Any change goes to the order policy the week it is known |

The 5% lean rule comes from Phase 3, where a method that leaned more than 5% low was not accepted. The other triggers are settings and should be tuned from the first quarter of records.

## Measures the cycle watches

| Measure | Why it matters | Where it is built |
|---|---|---|
| WAPE and bias by category and kind of demand | Shows where the forecast misses and which way | `src/metrics.py`, Phase 3 |
| Forecast value added | Shows what each step adds over the simple benchmark | `outputs/promo/forecast_value_added.csv` |
| Planner override hit rate | Shows whether changes beat the automatic forecast | `docs/adjustment_log.md`, `src/adjustment_log.py` |
| Share of units filled and chance of a stockout | Shows service the plan is likely to deliver | `outputs/inventory/scenario_summary.csv` |
| Supply needed against the run rate | Shows whether supply can follow the plan | `outputs/sop/supply_requirement_by_week.csv` |
| Safety stock in weeks of supply | Shows the stock the plan asks for | `outputs/inventory/safety_factors.csv` |

## How a decision is made

Each ask in the memo follows the same form so it can be compared with the others.

1. The options, each sized in units, weeks of supply or points of demand.
2. One recommendation and the reason.
3. An owner.
4. What would change the recommendation.

No ask carries a price, because none exists in the data. When finance supplies prices and holding cost, each option can be restated in money and the recommendations tested. Two are most likely to move: the flat 95% service target, which class targets could beat once items differ in value, and the 8 week calendar lock, if the commercial cost of locking turns out to be high.

## What the framework leaves open

* The supply ceiling by week is not in the data, so the supply review shows requirements and the business supplies the limit.
* The review capacity of planners is a setting. The 130 item list is a proposal.
* The lock date for promotions depends on how often promotions change after they are agreed, which the data does not show.
* Meeting timings assume a monthly cycle and can shift to the planning calendar of the organisation.
