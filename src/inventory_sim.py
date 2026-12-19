"""Phase 5, step 2: where will we run out of stock, and what if demand or lead times change?

The next 12 weeks are played forward item by item under a weekly order up to policy, many times over.

* Demand in each week is the forecast times a real error. An error is a 12 week run of what sold divided by what
  was forecast, taken from one item at one past forecast date in the Phase 3 backtest. Taking the whole run keeps
  the lean, the way errors repeat from week to week, and the heavy tail. Items are matched on variability (X, Y, Z)
  and on whether a promotion is known in the first two weeks.
* Lead times, late deliveries and starting stock are simulated (`sim_`) from the assumptions in `inventory_inputs`.
* Each week an item receives what has arrived, reviews its stock, orders up to its target, then demand happens.
  The target is the forecast over the lead time plus the review week, plus safety stock from `safety_stock`.
  Demand that stock cannot meet is lost.

The same random errors and delays are used in every scenario, so a difference between scenarios comes from the
scenario and not from luck.

    python -m src.inventory_sim

Writes plain CSV files to `outputs/inventory/`.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import inventory_inputs as ii
from src import safety_stock as ss
from src.forecast_data import load_panel
from src.forecast_promo_plan import promo_plan_matrix

OUT = ii.OUT
RATIO_CAP = 10.0                    # a week that sold more than ten times its forecast is capped, a guard against a near zero forecast
SHORT_EPS = 1e-6                    # a week is short when demand exceeded stock by more than this many units


@dataclass(frozen=True)
class Scenario:
    name: str
    demand_multiplier: float = 1.0      # how much more (or less) demand arrives than forecast
    notice_week: int | None = None      # from this week planners raise their forecast to match
    lead_time_shift: int = 0            # weeks added to every real lead time
    replan_lead_time: bool = False      # whether the order policy knows about the longer lead time
    on_time: bool = False               # a diagnostic switch: no delivery is ever late
    start_at_target: bool = False       # a diagnostic switch: every item starts with stock at its order up to target
    lot_weeks: float = 0.0              # orders come in whole lots of this many weeks of the item's average forecast, 0 for any size


SCENARIOS = [
    Scenario("Base case"),
    Scenario("Demand 20% higher, not noticed", demand_multiplier=1.2),
    Scenario("Demand 20% higher, noticed after 2 weeks", demand_multiplier=1.2, notice_week=2),
    Scenario("Lead times 1 week longer, not planned for", lead_time_shift=1),
    Scenario("Lead times 2 weeks longer, not planned for", lead_time_shift=2),
    Scenario("Lead times 1 week longer, planned for", lead_time_shift=1, replan_lead_time=True),
    Scenario("Lead times 2 weeks longer, planned for", lead_time_shift=2, replan_lead_time=True),
]


DIAGNOSTICS = [
    Scenario("Demand error only", on_time=True, start_at_target=True),
    Scenario("Plus a simulated starting stock", on_time=True),
]


def demand_pools(bt: ss.Backtest) -> dict[tuple, np.ndarray]:
    """Runs of 12 weekly error ratios from the backtest, by variability and whether a promotion was known."""
    usable = bt.valid & (bt.forecast > 0).all(axis=2) & np.isfinite(bt.actual).all(axis=2)
    ratio = np.minimum(bt.actual / np.where(bt.forecast > 0, bt.forecast, 1.0), RATIO_CAP)
    pools = {}
    for x in ss.XYZ:
        in_x = (bt.xyz == x)[:, None]
        for flag in (False, True):
            pools[(x, flag)] = ratio[usable & in_x & (bt.promoted == flag)].astype(np.float32)
        pools[(x, None)] = ratio[usable & in_x].astype(np.float32)
    pools[(None, None)] = ratio[usable].astype(np.float32)
    return pools


def sample_ratios(rng: np.random.Generator, pools: dict, xyz: np.ndarray, promoted: np.ndarray, runs: int) -> np.ndarray:
    """For each item, `runs` error runs drawn from the pool matching its variability and promotion."""
    out = np.ones((len(xyz), runs, 12), dtype=np.float32)
    for x in ss.XYZ:
        for flag in (False, True):
            rows = np.flatnonzero((xyz == x) & (promoted == flag))
            if not len(rows):
                continue
            pool = next(pools[k] for k in [(x, flag), (x, None), (None, None)] if len(pools[k]) >= ii.MIN_CALIBRATION_WINDOWS)
            out[rows] = pool[rng.integers(0, len(pool), size=(len(rows), runs))]
    return out


def draw_delays(rng: np.random.Generator, lead_group: np.ndarray, runs: int, weeks: int) -> np.ndarray:
    """Weeks each order arrives late, from the delay probabilities of its lead time group. Integers, 0 to 2."""
    u = rng.random((len(lead_group), runs, weeks), dtype=np.float32)
    delay = np.zeros(u.shape, dtype=np.int8)
    for g, v in ii.LEAD_GROUPS.items():
        rows = lead_group == g
        p0, p1 = v["sim_delay_probabilities"][0], v["sim_delay_probabilities"][1]
        delay[rows] = (u[rows] > p0).astype(np.int8) + (u[rows] > p0 + p1).astype(np.int8)
    return delay


def simulate(F: np.ndarray, lead_policy: np.ndarray, lead_real: np.ndarray, factor: np.ndarray, on_hand0: np.ndarray,
             pipeline0: np.ndarray, ratio: np.ndarray, delay: np.ndarray, demand_multiplier: float = 1.0,
             notice_week: int | None = None, review: int = ii.REVIEW_WEEKS, lot: np.ndarray | None = None) -> dict:
    """Play a group of items forward through the weeks, many futures at once.

    F, pipeline0 are items by weeks. lead_policy is the lead time the order policy believes, lead_real the one
    that happens before any delay. ratio is items by runs by weeks and delay the same, in whole weeks late.
    `lot`, when given, is a size in units per item. Every order is rounded up to a whole number of lots, which stands in for
    a minimum order quantity and a case or pallet size. Returns arrays of items by runs by weeks: shortage, stock left at the
    end of the week, units ordered, demand.
    """
    n, T = F.shape
    runs = ratio.shape[1]
    window = lead_policy + review
    padded = np.concatenate([F, np.repeat(F[:, -1:], int(window.max()), axis=1)], axis=1)
    cum = np.concatenate([np.zeros((n, 1)), np.cumsum(padded, axis=1)], axis=1)
    rows = np.arange(n)
    on_hand = np.repeat(on_hand0[:, None], runs, axis=1).astype(np.float64)
    arrivals = np.zeros((n, runs, T + int(lead_real.max()) + 8))
    arrivals[:, :, :T] += pipeline0[:, None, :]
    on_order = np.repeat(pipeline0.sum(axis=1)[:, None], runs, axis=1).astype(np.float64)
    shortage = np.zeros((n, runs, T))
    stock_left = np.zeros((n, runs, T))
    ordered = np.zeros((n, runs, T))
    demand = np.zeros((n, runs, T))
    item_grid, run_grid = np.meshgrid(rows, np.arange(runs), indexing="ij")
    for t in range(T):
        got = arrivals[:, :, t]
        on_hand += got
        on_order -= got
        seen_scale = demand_multiplier if (notice_week is not None and t >= notice_week) else 1.0
        target = (1.0 + factor) * (cum[rows, t + window] - cum[rows, t]) * seen_scale
        order = np.maximum(target[:, None] - (on_hand + on_order), 0.0)
        if lot is not None:
            order = np.where(order > 1e-9, np.ceil(order / lot[:, None] - 1e-9) * lot[:, None], 0.0)
        arrive_at = t + lead_real[:, None] + delay[:, :, t].astype(int)
        arrivals[item_grid, run_grid, arrive_at] += order
        on_order += order
        d = F[:, t][:, None] * ratio[:, :, t] * demand_multiplier
        sold = np.minimum(on_hand, d)
        shortage[:, :, t] = d - sold
        on_hand -= sold
        stock_left[:, :, t] = on_hand
        ordered[:, :, t] = order
        demand[:, :, t] = d
    return {"shortage": shortage, "stock_left": stock_left, "ordered": ordered, "demand": demand}


def summarise_items(res: dict, F: np.ndarray) -> dict[str, np.ndarray]:
    """Per item and week: chance of a stockout, expected lost units, expected stock, expected order, expected demand."""
    short = res["shortage"] > SHORT_EPS
    return {"p_stockout": short.mean(axis=1), "lost_units": res["shortage"].mean(axis=1), "stock_left": res["stock_left"].mean(axis=1),
            "ordered": res["ordered"].mean(axis=1), "demand": res["demand"].mean(axis=1),
            "p_any_stockout": short.any(axis=2).mean(axis=1), "p_order": (res["ordered"] > 0).mean(axis=1)}


def run_scenario(sc: Scenario, items: pd.DataFrame, F: np.ndarray, factor_for: callable, on_hand0: np.ndarray, pipeline0: np.ndarray,
                 ratio: np.ndarray, delay: np.ndarray, chunk: int = 500) -> dict[str, np.ndarray]:
    lead_plan = items.sim_lead_time_weeks.to_numpy()
    lead_real = lead_plan + sc.lead_time_shift
    lead_policy = lead_real if sc.replan_lead_time else lead_plan
    window = lead_policy + ii.REVIEW_WEEKS
    factor = factor_for(window)
    first_window = np.array([F[i, :int(w)].sum() for i, w in enumerate(window)])
    if sc.start_at_target:
        on_hand0 = np.maximum((1.0 + factor) * first_window - pipeline0.sum(axis=1), 0.0)
    if sc.on_time:
        delay = np.zeros_like(delay)
    lot = np.maximum(sc.lot_weeks * F.mean(axis=1), 1e-9) if sc.lot_weeks > 0 else None
    parts = []
    for start in range(0, len(items), chunk):
        s = slice(start, start + chunk)
        res = simulate(F[s], lead_policy[s], lead_real[s], factor[s], on_hand0[s], pipeline0[s], ratio[s], delay[s],
                       sc.demand_multiplier, sc.notice_week, lot=None if lot is None else lot[s])
        parts.append(summarise_items(res, F[s]))
    out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out["safety_stock"] = factor * first_window
    return out


def scenario_summary(sc: Scenario, out: dict, F: np.ndarray) -> dict:
    demand = out["demand"].sum()
    return {"scenario": sc.name, "fill_rate_pct": 100 * (1 - out["lost_units"].sum() / demand),
            "lost_units": float(out["lost_units"].sum()), "lost_units_pct_of_demand": 100 * out["lost_units"].sum() / demand,
            "items_with_a_stockout_week_over_20pct": int((out["p_stockout"].max(axis=1) >= 0.20).sum()),
            "share_of_items_pct": 100 * float((out["p_stockout"].max(axis=1) >= 0.20).mean()),
            "average_chance_of_a_stockout_in_a_week_pct": 100 * float(out["p_stockout"].mean()),
            "units_ordered_12_weeks": float(out["ordered"].sum()),
            "average_stock_weeks_of_cover": float(out["stock_left"].mean(axis=1).sum() / (F.sum(axis=1).sum() / F.shape[1])),
            "safety_stock_units": float(out["safety_stock"].sum())}


def build_inputs(runs: int = ii.N_RUNS, seed: int = ii.SEED):
    """Everything the simulation needs, drawn once so every scenario uses the same futures."""
    con = duckdb.connect()
    panel = load_panel(con)
    segments = pd.read_parquet(config.PROCESSED / "segments_item.parquet").reset_index()
    forecast_item = pd.read_csv(config.OUTPUTS / "forecast_item_next12.csv")
    items = ii.item_table(forecast_item, segments)
    wide = forecast_item.pivot(index="item_nbr", columns="horizon", values="forecast").reindex(items.item_nbr)
    F = wide.to_numpy(dtype=float)
    bt = ss.load_backtest(panel, segments)
    table = ss.SafetyTable(bt, ss.window_totals(bt), np.ones(len(bt.origin_idx), dtype=bool))
    plan = promo_plan_matrix(panel, con)
    n_hist = panel.promo_days.shape[1]
    codes = pd.Index(items.item_nbr).get_indexer(panel.series.item_nbr)
    plan_share = ii.item_promo_share(codes, len(items), plan[:, n_hist: n_hist + ii.PLAN_WEEKS])
    promoted = np.nan_to_num(np.nanmean(plan_share, axis=1), nan=0.0) >= ii.PROMO_SHARE_THRESHOLD
    xyz = items.xyz.to_numpy()
    p_item = items.service_target.to_numpy()

    def factor_for(window: np.ndarray) -> np.ndarray:
        return table.factor_matrix(xyz, window, p_item, promoted[:, None])[:, 0]

    rng = np.random.default_rng(seed)
    on_hand0, pipeline0 = ii.start_stock(F, items.sim_lead_time_weeks.to_numpy(), seed)
    ratio = sample_ratios(rng, demand_pools(bt), xyz, promoted, runs)
    delay = draw_delays(rng, items.lead_group.to_numpy(), runs, F.shape[1])
    items = items.assign(promotion_known=promoted, sim_on_hand=on_hand0, sim_start_cover_weeks=on_hand0 / np.maximum(F[:, 0], 1e-9))
    return {"items": items, "F": F, "factor_for": factor_for, "on_hand0": on_hand0, "pipeline0": pipeline0, "ratio": ratio,
            "delay": delay, "forecast_item": forecast_item, "pools": demand_pools(bt), "promoted": promoted,
            "table": table, "xyz": xyz}


def one_item(inputs: dict, item_nbr: int, scenario: Scenario = SCENARIOS[0], runs: int = 2000, seed: int = 11) -> dict:
    """Every future for one item, for a worked example. Returns the arrays of `simulate` for that item and its forecast."""
    items = inputs["items"]
    i = int(np.flatnonzero(items.item_nbr.to_numpy() == item_nbr)[0])
    rng = np.random.default_rng(seed)
    row = items.iloc[[i]]
    ratio = sample_ratios(rng, inputs["pools"], row.xyz.to_numpy(), inputs["promoted"][[i]], runs)
    delay = draw_delays(rng, row.lead_group.to_numpy(), runs, inputs["F"].shape[1])
    lead_plan = row.sim_lead_time_weeks.to_numpy()
    lead_real = lead_plan + scenario.lead_time_shift
    lead_policy = lead_real if scenario.replan_lead_time else lead_plan
    factor = inputs["factor_for"](np.repeat(lead_policy + ii.REVIEW_WEEKS, len(items)))[[i]]
    res = simulate(inputs["F"][[i]], lead_policy, lead_real, factor, inputs["on_hand0"][[i]], inputs["pipeline0"][[i]], ratio, delay,
                   scenario.demand_multiplier, scenario.notice_week)
    return {**{k: v[0] for k, v in res.items()}, "forecast": inputs["F"][i], "row": row.iloc[0]}


def example_table(inputs: dict, risk: pd.DataFrame) -> pd.DataFrame:
    """The projected stock, demand and stockout chance week by week for the riskiest item with a known promotion."""
    pick = risk[risk.promotion_known].iloc[0]
    res = one_item(inputs, int(pick.item_nbr))
    short = res["shortage"] > SHORT_EPS
    weeks = res["forecast"].shape[0]
    return pd.DataFrame({
        "item_nbr": int(pick.item_nbr), "family": pick.family, "week": np.arange(1, weeks + 1), "forecast": res["forecast"],
        "demand_p10": np.percentile(res["demand"], 10, axis=0), "demand_p50": np.percentile(res["demand"], 50, axis=0),
        "demand_p90": np.percentile(res["demand"], 90, axis=0),
        "stock_p10": np.percentile(res["stock_left"], 10, axis=0), "stock_p50": np.percentile(res["stock_left"], 50, axis=0),
        "stock_p90": np.percentile(res["stock_left"], 90, axis=0), "chance_of_stockout": short.mean(axis=0),
        "orders_p50": np.percentile(res["ordered"], 50, axis=0), "sim_lead_time_weeks": int(pick.sim_lead_time_weeks),
        "safety_stock_units": float(pick.safety_stock_units)}).round(2)


def run(runs: int = ii.N_RUNS) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    ii.write_assumptions()
    inputs = build_inputs(runs)
    items, F, factor_for, on_hand0, pipeline0 = inputs["items"], inputs["F"], inputs["factor_for"], inputs["on_hand0"], inputs["pipeline0"]
    ratio, delay, forecast_item = inputs["ratio"], inputs["delay"], inputs["forecast_item"]
    results = {sc.name: run_scenario(sc, items, F, factor_for, on_hand0, pipeline0, ratio, delay) for sc in SCENARIOS + DIAGNOSTICS}
    summary = pd.DataFrame([{"kind": "scenario" if sc in SCENARIOS else "diagnostic", **scenario_summary(sc, results[sc.name], F)}
                            for sc in SCENARIOS + DIAGNOSTICS])
    base = results[SCENARIOS[0].name]
    weeks = sorted(forecast_item.week_start.unique())
    rows = []
    for sc in SCENARIOS + DIAGNOSTICS:
        r = results[sc.name]
        for w in range(F.shape[1]):
            rows.append({"scenario": sc.name, "week": w + 1, "week_start": weeks[w], "share_of_items_short_pct": 100 * float(r["p_stockout"][:, w].mean()),
                         "lost_units": float(r["lost_units"][:, w].sum()), "demand_units": float(r["demand"][:, w].sum()),
                         "orders_units": float(r["ordered"][:, w].sum())})
    by_week = pd.DataFrame(rows)

    plan_rows = pd.DataFrame({"item_nbr": np.repeat(items.item_nbr.to_numpy(), F.shape[1]),
                              "week": np.tile(np.arange(1, F.shape[1] + 1), len(items)),
                              "week_start": np.tile(weeks, len(items)),
                              "forecast": F.reshape(-1), "planned_shipment_units": base["ordered"].reshape(-1),
                              "expected_stock_at_week_end": base["stock_left"].reshape(-1),
                              "chance_of_stockout": base["p_stockout"].reshape(-1), "expected_lost_units": base["lost_units"].reshape(-1)}).round(3)
    risk = items[["item_nbr", "family", "abc", "xyz", "treatment", "lead_group", "sim_lead_time_weeks", "promotion_known", "sim_start_cover_weeks"]].copy()
    risk["forecast_12_weeks"] = F.sum(axis=1)
    risk["chance_of_any_stockout"] = base["p_any_stockout"]
    risk["worst_week_chance"] = base["p_stockout"].max(axis=1)
    risk["worst_week"] = base["p_stockout"].argmax(axis=1) + 1
    risk["expected_lost_units"] = base["lost_units"].sum(axis=1)
    risk["lost_units_pct_of_demand"] = 100 * risk.expected_lost_units / np.maximum(base["demand"].sum(axis=1), 1e-9)
    risk["safety_stock_units"] = base["safety_stock"]
    queue_path = config.OUTPUTS / "planner" / "planner_queue_next2weeks.csv"
    if queue_path.exists():
        queue = pd.read_csv(queue_path)[["item_nbr", "rank"]].rename(columns={"rank": "planner_queue_rank"})
        risk = risk.merge(queue, on="item_nbr", how="left")
    risk = risk.sort_values("expected_lost_units", ascending=False).reset_index(drop=True).round(3)

    example = example_table(inputs, risk)
    example.to_csv(OUT / "example_item_projection.csv", index=False)
    summary.to_csv(OUT / "scenario_summary.csv", index=False)
    by_week.to_csv(OUT / "scenario_by_week.csv", index=False)
    plan_rows.to_csv(OUT / "shipment_plan_next12.csv", index=False)
    risk.to_csv(OUT / "stockout_risk_by_item.csv", index=False)
    return {"summary": summary, "by_week": by_week, "risk": risk, "plan": plan_rows, "items": items, "F": F, "results": results}


def main() -> None:
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    out = run()
    print(out["summary"].round(2).to_string(index=False))
    print(out["risk"].head(12).to_string(index=False))


if __name__ == "__main__":
    main()
