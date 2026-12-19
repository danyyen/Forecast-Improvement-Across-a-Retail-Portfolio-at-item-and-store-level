"""Collect the visual proof for each business question into one folder per question.

    python -m src.proof_pack

Writes reports/proof_by_question/. Each question gets a folder holding copies of its
charts (in reading order) and a short answer page. The answers quote results already
in the phase reports. Nothing is recalculated here.
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "proof_by_question"

QUESTIONS = [
    {
        "folder": "Q1_what_will_we_sell_next_12_weeks",
        "question": "What should we sell over the next 4 to 12 weeks?",
        "answer": [
            "The forecast for the 12 weeks from 14 August 2017 is 67.6 million units across 3,859 items, each with a low and high end.",
            "One item across the account is about 80% accurate, and one item in one store about 67%. At store level the error grows from 27% in week 1 to 35% in week 12.",
            "On forecast dates the method had not seen, 82% of outcomes landed inside a range aimed at 80%.",
            "In weeks 1 and 2 the forecast is split into baseline and promotion effect: 327,199 and 350,460 units of promotion effect (6.5% and 6.9% of the forecast).",
            "On scaled error, which gives slow sellers the same say as big sellers, the champion wins on variable series but not on occasional and lumpy ones (13% of series, about 3% of units). For the same coverage its range is 8% narrower for one item in one store and 19% narrower for one item across the account.",
        ],
        "charts": [
            ("p3_11_next_12_weeks", "The forecast for the next 12 weeks"),
            ("p3_09_one_forecast", "One typical item: forecast, range and what sold"),
            ("p3_08_range_coverage", "The range holds: 82% of outcomes inside a range aimed at 80%"),
            ("p3_03_error_by_horizon", "Accuracy by weeks ahead"),
            ("p3_06_planning_level", "Error at store level and item level"),
            ("p4_05_promotion_volume_by_category", "Where the promotion volume sits in weeks 1 and 2"),
            ("p3_15_scaled_error_by_kind", "Scaled error: where machine learning does not win"),
            ("p3_16_range_sharpness", "A better forecast gives a tighter range for the same coverage"),
        ],
        "details": "reports/phase3_forecasting.md, reports/phase4_promotions.md, outputs/profile/forecast_scores_scaled.csv",
    },
    {
        "folder": "Q2_which_items_are_underforecast",
        "question": "Which items are consistently underforecast?",
        "answer": [
            "120 items (3% of the range, 7% of volume) were forecast more than 10% too low on at least 6 of the 8 backtest dates. 90 of the 120 are A items. A further 307 items lean high, and the other 88% are balanced.",
            "Promoted weeks lean low too. Weeks 1 and 2 with a promotion run about 5% low, heavy promoted weeks 14% low.",
            "The biggest gap is promoted weeks after week 2: they hold 34% of the units and are forecast 17% low, because the promotion calendar only reaches two weeks.",
        ],
        "charts": [
            ("p3_10_items_that_lean", "Items that lean"),
            ("p4_09_promoted_weeks_lean_low", "Promoted weeks are forecast low, most on slower shelves"),
            ("p4_10_promotions_beyond_the_plan", "Promotions beyond the two week plan are the biggest gap"),
        ],
        "details": "reports/phase3_forecasting.md, reports/phase4_promotions.md, outputs/item_forecast_accuracy.csv",
    },
    {
        "folder": "Q3_how_much_extra_demand_do_promotions_create",
        "question": "How much extra demand do promotions create?",
        "answer": [
            "On daily sellers, which carry 64% of the units, a heavy promoted week lifts sales by about 57% and a light week by about 15%. Across all daily sellers promotions add about 4.7% to units sold.",
            "Slower shelves show bigger lifts (up to 200%), which include stocking effects the data cannot separate out, and they sell less the week after.",
            "The typical single promotion lifts 33%, and 22% of promotions show no lift at all.",
            "Two methods agree within 5 points on the first heavy week of daily sellers (48% and 43%).",
        ],
        "charts": [
            ("p4_01_uplift_by_selling_frequency", "Heavy promotions lift daily sellers by about 57%"),
            ("p4_02_uplift_by_category", "Lift by category"),
            ("p4_03_week_after_a_promotion", "The week after a promotion"),
            ("p4_04_two_methods_agree", "Two methods land within 5 points"),
            ("p4_05_promotion_volume_by_category", "Where the promotion volume sits"),
            ("p4_06_three_measures_of_lift", "Three ways to measure the lift agree on daily sellers"),
        ],
        "details": "reports/phase4_promotions.md, outputs/promo/",
    },
    {
        "folder": "Q4_which_items_need_a_planner",
        "question": "Which items need a planner?",
        "answer": [
            "A ranked queue of 100 items for the next two weeks holds 36% of the units at stake and 12% of the forecast units. 61 are there for a big promotion, 23 because the forecast leans the same way each time, and 16 are new items.",
            "The queue misses some of the biggest stockout risks, so the memo recommends one weekly list of 130 items: the queue plus the top 50 stockout items. It covers 21% of expected lost units, against 12% for the queue alone.",
            "Overrides pay only when they are right often enough: a 20% change in promoted weeks 1 and 2 needs a 73% hit rate. A blanket multiplier lost 1.8 points of accuracy. These hit rates are simulated, because no override record exists.",
        ],
        "charts": [
            ("p4_12_queue_coverage", "100 items hold 36% of the units at stake"),
            ("p4_13_queue_reasons", "What puts items on the list"),
            ("p5_08_items_most_at_risk", "The items with the most expected lost units"),
            ("p6_07_planner_time", "One weekly list of 130 items covers 21% of expected lost units"),
            ("p4_14_override_break_even", "How often an override must be right (simulated)"),
            ("p4_15_rule_versus_planner", "A blanket rule against simulated planners"),
        ],
        "details": "reports/phase4_promotions.md, reports/phase5_inventory.md, reports/phase6_sop_decision_memo.md, outputs/planner/planner_queue_next2weeks.csv",
    },
    {
        "folder": "Q5_where_will_we_run_out_of_stock",
        "question": "Where will we run out of stock?",
        "answer": [
            "In the base case the account fills 92.4% of demand over the 12 weeks, so 7.6% is lost. Simulated late deliveries cause 46% of that loss.",
            "Stockouts build from week 3: under 1% of items are short in week 1, 4% in week 2 and 12% to 15% from week 3.",
            "Grocery I and beverages hold 56% of the lost units. Variable and lumpy items lose the most: 14.6% and 19.6% of demand against 6.1% for steady items.",
            "The item list is in outputs/inventory/stockout_risk_by_item.csv. Lead times, late deliveries and starting stock are simulated, so levels move with those inputs.",
        ],
        "charts": [
            ("p5_05_where_lost_sales_come_from", "Where lost sales come from"),
            ("p5_06_stockout_risk_by_week", "Stockout risk by week"),
            ("p5_07_lost_units_by_category", "Lost units by category"),
            ("p5_08_items_most_at_risk", "The items most at risk"),
            ("p5_09_one_item_projection", "One promoted item projected over 12 weeks"),
        ],
        "details": "reports/phase5_inventory.md, outputs/inventory/",
    },
    {
        "folder": "Q6_how_much_safety_stock",
        "question": "How much safety stock should we carry?",
        "answer": [
            "A 95% service target takes about 1.2 weeks of cover. Going to 99% takes 2.1 times that stock to win back about 4 points of sales, so the memo recommends keeping 95% for every item.",
            "Promoted weeks need about three times the buffer of normal weeks on variable items, and allowing for known promotions brings service in promoted windows back toward target.",
            "In the 12 week plan the base case holds 6.3 million units of safety stock (6.27 million). Without prices, stock is measured in units and weeks of cover.",
            "The trade off is also stated without a price. A 99% target holds 1.8 units of stock, counted as stock held on average over the 12 weeks, for each unit of sales won back, and across eight tests of the simulated inputs it stayed between 1.1 and 3.5.",
            "Orders in whole lots act like extra safety stock: a one week lot lifts average stock from 1.1 to 1.45 weeks of cover, so the stock figures are a floor for items ordered in cases.",
        ],
        "charts": [
            ("p5_01_service_vs_stock", "Service level against stock"),
            ("p5_02_promotion_needs_more_stock", "Promoted weeks need more stock"),
            ("p5_03_service_in_promoted_windows", "Service in promoted windows"),
            ("p5_04_range_misses_promoted_weeks", "The range misses on the high side in promoted weeks"),
            ("p6_04_service_target_trade_off", "99% doubles the stock to win back 4 points of sales"),
            ("p6_11_sensitivity_of_simulated_inputs", "A 99% target costs 1.1 to 3.5 units of stock per unit won back"),
            ("p5_13_order_lots", "Whole lot ordering trades fewer orders for more stock"),
        ],
        "details": "reports/phase5_inventory.md, reports/phase6_sop_decision_memo.md (Ask 1), outputs/inventory/safety_factors.csv, outputs/sop/break_even_ratios.csv",
    },
    {
        "folder": "Q7_what_if_demand_rises_or_lead_times_lengthen",
        "question": "What if demand rises 20% or lead times lengthen?",
        "answer": [
            "Demand 20% above forecast loses 13.6% of demand if nobody notices, and 9.2% if planners raise the forecast after 2 weeks. Each week of delay costs about half a point.",
            "A lead time one week longer loses 19.3% if the order policy is not told, and 7.6% if it is. Two weeks longer loses 31.7% unplanned and 12.0% planned.",
            "Planning for a lead time two weeks longer needs 1.9 times the safety stock, and fill rate still falls to 88.0%.",
            "A promotion calendar locked 4 weeks ahead frees about 0.5 million units of safety stock (about 8.5%).",
            "These results were tested by moving the simulated inputs one at a time. Each week of delay in noticing a 20% rise cost between 0.4 and 0.6 points of demand in every setting.",
        ],
        "charts": [
            ("p5_10_scenarios_lost_sales", "Scenarios: share of demand lost"),
            ("p5_11_cost_of_longer_lead_times", "The cost of planning for longer lead times"),
            ("p6_08_reaction_speed", "Each week of delay costs half a point of sales"),
            ("p6_05_delivery_reliability_in_stock", "Halving late deliveries equals 2 million units of stock"),
            ("p5_12_calendar_saves_stock", "A longer calendar saves stock"),
            ("p6_06_calendar_lock", "Calendar lock: stock saved and lean removed"),
            ("p6_11_sensitivity_of_simulated_inputs", "The conclusions across eight settings of the simulated inputs"),
        ],
        "details": "reports/phase5_inventory.md, reports/phase6_sop_decision_memo.md, outputs/inventory/scenario_summary.csv, outputs/sop/",
    },
    {
        "folder": "Q8_what_should_leadership_approve",
        "question": "What should leadership approve this cycle?",
        "answer": [
            "Five asks, ranked: keep a 95% service target; put delivery reliability and lead time changes on a standing footing; lock the promotion calendar 8 weeks ahead (never less than 4); review one weekly list of 130 items; check demand every week.",
            "The demand plan is 67.6 million units, 3.8% under the last 12 weeks of sales, and peaks in weeks 8 and 12.",
            "In the simulation the package lifts the share of demand filled from 92.4% to 94.0%, and its busiest week needs 7.7% headroom over the recent run rate.",
            "Supply is shown as a requirement, because the data holds no capacity. No prices are assumed anywhere.",
            "The simulated inputs were moved one at a time across eight settings. The order of the options held in every one. The levels moved: demand lost at a 95% target ran from 6.0% to 10.7%.",
        ],
        "charts": [
            ("p6_10_five_asks", "Five asks for leadership"),
            ("p6_01_plan_against_recent_sales", "The demand plan against recent sales"),
            ("p6_02_plan_against_recent_sales_by_category", "The same by category"),
            ("p6_03_what_each_ask_needs_from_supply", "What each ask needs from supply"),
            ("p6_04_service_target_trade_off", "Ask 1: service target trade off"),
            ("p6_05_delivery_reliability_in_stock", "Ask 2: delivery reliability"),
            ("p6_06_calendar_lock", "Ask 3: calendar lock"),
            ("p6_07_planner_time", "Ask 4: planner time"),
            ("p6_08_reaction_speed", "Ask 5: reaction speed"),
            ("p6_09_sop_cycle", "The S&OP cycle"),
            ("p6_11_sensitivity_of_simulated_inputs", "How far the simulated inputs can move the numbers"),
        ],
        "details": "reports/phase6_sop_decision_memo.md, docs/sop_framework.md, outputs/sop/",
    },
]


def write_question(q: dict, figs: Path = FIGS, out: Path = OUT) -> list[str]:
    """Copy the charts for one question and write its answer page. Returns names of missing charts."""
    folder = out / q["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    missing = []
    lines = [f"# {q['question']}", "", "## The answer", ""]
    lines += [f"* {a}" for a in q["answer"]]
    lines += ["", "## The visual proof", ""]
    for i, (name, caption) in enumerate(q["charts"], start=1):
        src = figs / f"{name}.png"
        if not src.exists():
            missing.append(name)
            continue
        shutil.copy2(src, folder / f"{i:02d}_{name}.png")
        lines += [f"**{i}. {caption}**", "", f"![{caption}]({i:02d}_{name}.png)", ""]
    lines += ["## Where the detail sits", "", q["details"], ""]
    (folder / "00_answer.md").write_text("\n".join(lines), encoding="utf-8")
    return missing


def write_index(questions: list[dict] = QUESTIONS, out: Path = OUT) -> None:
    status = {
        0: "Answered. Item level forecasts and ranges. Weeks 3 to 12 carry no known promotion.",
        1: "Answered. 120 items lean low, and promoted weeks beyond week 2 lean low.",
        2: "Answered for daily sellers. Slower shelves include stocking effects. Produce and a few categories have no clean read.",
        3: "Answered. Override hit rates are simulated, because no override record exists.",
        4: "Answered, with simulated lead times, late deliveries and starting stock.",
        5: "Answered in units and weeks of cover. No prices exist, so no money figure.",
        6: "Answered, with simulated lead times and late deliveries. Supply is uncapped.",
        7: "Answered as five ranked asks. Supply shown as a requirement, since no capacity exists.",
    }
    lines = ["# Visual proof for the eight business questions", "",
             "One folder per question. Each holds the charts that answer it, numbered in reading order, and a page `00_answer.md` with the answer in plain words.", "",
             "| Question | Folder | Charts | Status |", "|---|---|---|---|"]
    for i, q in enumerate(questions):
        lines.append(f"| {q['question']} | `{q['folder']}/` | {len(q['charts'])} | {status[i]} |")
    lines += ["", "The folders hold copies. The originals stay in `reports/figures/`, and `python -m src.proof_pack` rebuilds this folder.", "",
              "Every simulated input (lead times, late deliveries, starting stock, planner hit rates) is labelled where it appears. No prices are assumed anywhere.", ""]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    problems = []
    for q in QUESTIONS:
        missing = write_question(q)
        problems += [f"{q['folder']}: {m}" for m in missing]
        print(f"{q['folder']:55s} {len(q['charts']) - len(missing)} charts")
    write_index()
    if problems:
        raise SystemExit("Missing charts:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
