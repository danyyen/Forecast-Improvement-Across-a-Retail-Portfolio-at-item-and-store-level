# Visual proof for the eight business questions

One folder per question. Each holds the charts that answer it, numbered in reading order, and a page `00_answer.md` with the answer in plain words.

| Question | Folder | Charts | Status |
|---|---|---|---|
| What should we sell over the next 4 to 12 weeks? | `Q1_what_will_we_sell_next_12_weeks/` | 8 | Answered. Item level forecasts and ranges. Weeks 3 to 12 carry no known promotion. |
| Which items are consistently underforecast? | `Q2_which_items_are_underforecast/` | 3 | Answered. 120 items lean low, and promoted weeks beyond week 2 lean low. |
| How much extra demand do promotions create? | `Q3_how_much_extra_demand_do_promotions_create/` | 6 | Answered for daily sellers. Slower shelves include stocking effects. Produce and a few categories have no clean read. |
| Which items need a planner? | `Q4_which_items_need_a_planner/` | 6 | Answered. Override hit rates are simulated, because no override record exists. |
| Where will we run out of stock? | `Q5_where_will_we_run_out_of_stock/` | 5 | Answered, with simulated lead times, late deliveries and starting stock. |
| How much safety stock should we carry? | `Q6_how_much_safety_stock/` | 7 | Answered in units and weeks of cover. No prices exist, so no money figure. |
| What if demand rises 20% or lead times lengthen? | `Q7_what_if_demand_rises_or_lead_times_lengthen/` | 7 | Answered, with simulated lead times and late deliveries. Supply is uncapped. |
| What should leadership approve this cycle? | `Q8_what_should_leadership_approve/` | 11 | Answered as five ranked asks. Supply shown as a requirement, since no capacity exists. |

The folders hold copies. The originals stay in `reports/figures/`, and `python -m src.proof_pack` rebuilds this folder.

Every simulated input (lead times, late deliveries, starting stock, planner hit rates) is labelled where it appears. No prices are assumed anywhere.
