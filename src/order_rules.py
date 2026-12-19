"""Phase 5, extra step: what if orders must come in whole lots?

    python -m src.order_rules

The base simulation lets each order be any size. A real order often has a minimum quantity or must be a whole number of
cases or pallets. The data holds no pack sizes, so a lot here is a number of weeks of the item's average forecast. Every
order is rounded up to a whole number of lots. A lot of 0 is the base case, and a lot of 2 means orders come in steps of
two weeks of sales.

The same 500 futures, the same safety stock and the same late deliveries are used for every lot, so a difference comes
from the lot. Lead times, late deliveries and starting stock are simulated (`sim_`).

Writes `outputs/inventory/order_lot_test.csv`.
"""
from __future__ import annotations

import pandas as pd

from src import inventory_sim as sim
from src import inventory_inputs as ii

LOT_WEEKS = (0.0, 0.5, 1.0, 2.0, 4.0)


def lot_row(lot_weeks: float, out: dict, F, run_rate: float | None = None) -> dict:
    sc = sim.Scenario(f"lot {lot_weeks}", lot_weeks=lot_weeks)
    s = sim.scenario_summary(sc, out, F)
    weekly_orders = out["ordered"].sum(axis=0)
    orders_per_item = float(out["p_order"].mean() * F.shape[1])
    weekly_forecast = float(F.sum(axis=1).sum() / F.shape[1])
    row = {"lot_weeks_of_forecast": lot_weeks, "fill_rate_pct": s["fill_rate_pct"], "lost_units_pct_of_demand": s["lost_units_pct_of_demand"],
           "average_stock_weeks_of_cover": s["average_stock_weeks_of_cover"], "safety_stock_units": s["safety_stock_units"],
           "units_ordered_12_weeks": s["units_ordered_12_weeks"], "orders_per_item_12_weeks": orders_per_item,
           "average_order_weeks_of_forecast": float(s["units_ordered_12_weeks"] / max(out["p_order"].sum() * 1.0, 1e-9) / (weekly_forecast / F.shape[0]))}
    if run_rate:
        row["peak_week_orders_vs_run_rate_pct"] = 100 * (weekly_orders.max() / run_rate - 1)
    return row


def run(runs: int = ii.N_RUNS) -> pd.DataFrame:
    from src import sop_options as so
    inputs = sim.build_inputs(runs)
    items, F = inputs["items"], inputs["F"]
    run_rate = float(so.recent_run_rate(items).run_rate_units.sum())
    rows = []
    for lot in LOT_WEEKS:
        out = sim.run_scenario(sim.Scenario(f"lot {lot}", lot_weeks=lot), items, F, inputs["factor_for"], inputs["on_hand0"],
                               inputs["pipeline0"], inputs["ratio"], inputs["delay"])
        rows.append(lot_row(lot, out, F, run_rate))
    return pd.DataFrame(rows)


def main() -> None:
    pd.set_option("display.width", 220)
    ii.OUT.mkdir(parents=True, exist_ok=True)
    table = run()
    table.round(3).to_csv(ii.OUT / "order_lot_test.csv", index=False)
    print(table.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
