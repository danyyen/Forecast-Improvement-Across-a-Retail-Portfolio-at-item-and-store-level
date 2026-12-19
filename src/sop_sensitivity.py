"""Phase 6, step 2: do the recommendations survive if the simulated inputs are wrong?

    python -m src.sop_sensitivity

The lead times, late deliveries and starting stock behind Phases 5 and 6 are simulated, so the levels (for example the
7.6% of demand lost) depend on them. This step moves each simulated input up and down, one at a time, reruns the key
options on the same futures, and reads off whether the conclusions behind the five asks hold.

Each setting uses the same random draws for demand errors and the same uniform draws for late deliveries, so a
difference between settings comes from the setting and not from luck.

* Late deliveries: the chance of a late delivery is multiplied by 0, 0.5, 1, 1.5 and 2.
* Lead times: every lead time is one week shorter (never below one week) or one week longer, and the order policy knows.
* Starting stock: stock on hand and on the way is multiplied by 0.5 and 1.5.

For every setting the 95%, 97% and 99% service targets are run, and demand 20% above forecast noticed after 1 week,
8 weeks and never. The late delivery settings also include the run with no late deliveries, to read off how much of
the loss late deliveries cause.

Writes `outputs/sop/sensitivity_runs.csv` and `sensitivity_summary.csv`.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src import config
from src import inventory_inputs as ii
from src import inventory_sim as sim
from src import sop_options as so

OUT = config.OUTPUTS / "sop"
LATE_MULTIPLIERS = (0.5, 1.0, 1.5, 2.0)
LEAD_SHIFTS = (-1, 1)
STOCK_MULTIPLIERS = (0.5, 1.5)
TARGETS = (0.95, 0.97, 0.99)
NOTICE = (1, 8, None)                                  # weeks before planners raise the forecast, None for never
UNIFORM_SEED = ii.SEED + 2


@dataclass(frozen=True)
class Setting:
    name: str
    kind: str
    late_multiplier: float = 1.0
    lead_shift: int = 0
    stock_multiplier: float = 1.0


def settings() -> list[Setting]:
    out = [Setting(f"Late deliveries x{m:g}", "Late deliveries", late_multiplier=m) for m in LATE_MULTIPLIERS]
    out += [Setting(f"Lead times {s:+d} week", "Lead times", lead_shift=s) for s in LEAD_SHIFTS]
    out += [Setting(f"Starting stock x{m:g}", "Starting stock", stock_multiplier=m) for m in STOCK_MULTIPLIERS]
    return out


def delays_from(u: np.ndarray, lead_group: np.ndarray, multiplier: float) -> np.ndarray:
    """Weeks late (0, 1 or 2) for each order, from fixed uniform draws, with the chance of lateness scaled by `multiplier`."""
    delay = np.zeros(u.shape, dtype=np.int8)
    for g, v in ii.LEAD_GROUPS.items():
        rows = lead_group == g
        p0, p1 = v["sim_delay_probabilities"][0], v["sim_delay_probabilities"][1]
        late1 = min(p1 * multiplier, 1.0)
        late2 = min((1.0 - p0 - p1) * multiplier, 1.0 - late1)
        on_time = 1.0 - late1 - late2
        delay[rows] = (u[rows] > on_time).astype(np.int8) + (u[rows] > on_time + late1).astype(np.int8)
    return delay


def shifted_items(items: pd.DataFrame, shift: int) -> pd.DataFrame:
    """The item table with every planned lead time moved by `shift` weeks, never below one week."""
    return items.assign(sim_lead_time_weeks=np.maximum(items.sim_lead_time_weeks.to_numpy() + shift, 1))


def run_one(inputs: dict, setting: Setting, sc: sim.Scenario, factor_for, u: np.ndarray, lead_group: np.ndarray) -> dict:
    items = shifted_items(inputs["items"], setting.lead_shift)
    delay = delays_from(u, lead_group, setting.late_multiplier)
    return sim.run_scenario(sc, items, inputs["F"], factor_for, inputs["on_hand0"] * setting.stock_multiplier,
                            inputs["pipeline0"] * setting.stock_multiplier, inputs["ratio"], delay)


def measures(out: dict, F: np.ndarray) -> dict:
    s = sim.scenario_summary(sim.Scenario("x"), out, F)
    return {"lost_units": s["lost_units"], "lost_pct": s["lost_units_pct_of_demand"], "safety_stock_units": s["safety_stock_units"],
            "average_stock_units": s["average_stock_weeks_of_cover"] * float(F.sum(axis=1).sum() / F.shape[1]),
            "orders_units": s["units_ordered_12_weeks"], "peak_week_orders": float(out["ordered"].sum(axis=0).max())}


def stock_per_unit_won_back(a: dict, b: dict, key: str = "average_stock_units") -> float:
    """Extra stock held per unit of sales won back, going from option `a` (lower target) to `b`.

    `key` is the stock counted: the average stock held over the 12 weeks, which is what holding cost is charged on, or
    `safety_stock_units`, the rise in the target, which is higher because stock is drawn down and sold.
    """
    won = a["lost_units"] - b["lost_units"]
    return float((b[key] - a[key]) / won) if won > 0 else float("nan")


def run_setting(inputs: dict, setting: Setting, run_rate: float, queue: pd.DataFrame, full: bool = True) -> list[dict]:
    items, F = inputs["items"], inputs["F"]
    lead_group = items.lead_group.to_numpy()
    u = np.random.default_rng(UNIFORM_SEED).random((len(items), inputs["ratio"].shape[1], F.shape[1]), dtype=np.float32)
    rows = []
    runs = {}
    for p in TARGETS if full else TARGETS[:1]:
        out = run_one(inputs, setting, sim.Scenario(f"service {p}"), so.factor_for_service(inputs, p), u, lead_group)
        runs[p] = out
        rows.append({"setting": setting.name, "kind": setting.kind, "run": f"Service target {p:.0%}", **measures(out, F)})
    if full:
        for wk in NOTICE:
            label = "not noticed" if wk is None else f"noticed after {wk} week{'s' if wk > 1 else ''}"
            out = run_one(inputs, setting, sim.Scenario(label, demand_multiplier=1.2, notice_week=wk), inputs["factor_for"], u, lead_group)
            rows.append({"setting": setting.name, "kind": setting.kind, "run": f"Demand 20% higher, {label}", **measures(out, F)})
    base = runs[0.95]
    risk = pd.DataFrame({"item_nbr": items.item_nbr, "expected_lost_units": base["lost_units"].sum(axis=1)})
    cov = so.watchlist_coverage(risk, queue, sizes=(50,)).set_index("list").share_of_expected_lost_units_pct
    rows[0]["queue_share_of_lost_pct"] = float(cov["Planner queue (top 100)"])
    rows[0]["queue_plus_top50_share_of_lost_pct"] = float(cov["Queue plus stockout list (top 50)"])
    rows[0]["run_rate_weekly"] = run_rate
    return rows


def summarise(runs: pd.DataFrame) -> pd.DataFrame:
    """One row per setting with the figures behind each ask."""
    rows = []
    for name, g in runs.groupby("setting", sort=False):
        r = g.set_index("run")
        if "Service target 99%" not in r.index:
            continue
        t95, t97, t99 = r.loc["Service target 95%"], r.loc["Service target 97%"], r.loc["Service target 99%"]
        row = {"setting": name, "kind": g.kind.iloc[0],
               "lost_pct_at_95": t95.lost_pct, "lost_pct_at_99": t99.lost_pct, "safety_stock_at_95_units": t95.safety_stock_units,
               "stock_ratio_99_vs_95": t99.safety_stock_units / t95.safety_stock_units,
               "stock_per_unit_won_back_95_to_97": stock_per_unit_won_back(t95, t97),
               "stock_per_unit_won_back_97_to_99": stock_per_unit_won_back(t97, t99),
               "stock_per_unit_won_back_95_to_99": stock_per_unit_won_back(t95, t99),
               "target_per_unit_won_back_95_to_99": stock_per_unit_won_back(t95, t99, "safety_stock_units")}
        n1, n8, nn = r.loc["Demand 20% higher, noticed after 1 week"], r.loc["Demand 20% higher, noticed after 8 weeks"], r.loc["Demand 20% higher, not noticed"]
        row.update({"lost_pct_reacting_in_1_week": n1.lost_pct, "lost_pct_never_reacting": nn.lost_pct,
                    "points_lost_per_week_of_delay": (n8.lost_pct - n1.lost_pct) / 7,
                    "peak_week_orders_vs_run_rate_when_reacting_in_1_week": float(n1.peak_week_orders / t95.run_rate_weekly)})
        row["queue_share_of_lost_pct"] = t95.queue_share_of_lost_pct
        row["queue_plus_top50_share_of_lost_pct"] = t95.queue_plus_top50_share_of_lost_pct
        rows.append(row)
    return pd.DataFrame(rows)


def late_delivery_share(runs: pd.DataFrame, no_late_lost_pct: float) -> pd.DataFrame:
    """Share of the loss that late deliveries cause at each late delivery setting, against a run with none."""
    g = runs[(runs.kind == "Late deliveries") & (runs.run == "Service target 95%")]
    return pd.DataFrame({"setting": g.setting.to_numpy(), "lost_pct_at_95": g.lost_pct.to_numpy(),
                         "lost_pct_with_no_late_deliveries": no_late_lost_pct,
                         "share_of_loss_from_late_deliveries_pct": 100 * (1 - no_late_lost_pct / g.lost_pct.to_numpy())})


def main() -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = sim.build_inputs()
    items = inputs["items"]
    run_rate = float(so.recent_run_rate(items).run_rate_units.sum())
    queue = pd.read_csv(config.OUTPUTS / "planner" / "planner_queue_next2weeks.csv")
    rows = []
    for st in settings():
        print("running", st.name, flush=True)
        rows += run_setting(inputs, st, run_rate, queue)
    print("running no late deliveries", flush=True)
    none = Setting("Late deliveries x0", "Late deliveries", late_multiplier=0.0)
    rows += run_setting(inputs, none, run_rate, queue, full=False)
    runs = pd.DataFrame(rows)
    no_late = float(runs[runs.setting == none.name].lost_pct.iloc[0])
    summary = summarise(runs)
    share = late_delivery_share(runs, no_late)
    summary = summary.merge(share[["setting", "share_of_loss_from_late_deliveries_pct"]], on="setting", how="left")
    runs.round(4).to_csv(OUT / "sensitivity_runs.csv", index=False)
    summary.round(4).to_csv(OUT / "sensitivity_summary.csv", index=False)
    print(summary.round(2).T.to_string())


if __name__ == "__main__":
    main()
