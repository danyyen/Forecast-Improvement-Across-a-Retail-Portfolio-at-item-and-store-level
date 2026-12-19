"""Phase 6, step 1: put numbers on each ask for leadership.

The S&OP memo asks leadership for five decisions. Phases 4 and 5 already hold most of the evidence. This step fills the
gaps with a few more runs of the Phase 5 simulation, on the same 500 futures, so every option is compared on equal terms.

* Service target. The same 3,859 items are run at 90%, 95%, 98% and 99%, with simulated late deliveries in place.
* Supplier delivery. The simulated late deliveries are halved and removed, and the stock that would buy the same
  result is read off the service sweep.
* Promotion calendar. The Phase 5 saving (a share of safety stock) is applied to each lead time group's stock.
* Planner time. The Phase 4 queue and the Phase 5 stockout list are laid side by side to see what each covers.
* Reaction speed. Demand 20% above forecast is noticed after 1, 2, 4 and 8 weeks.

Supply is not capped anywhere, because the data holds no capacity. Each option reports the supply it would ask for,
as weekly orders against the run rate of the last 12 weeks of sales. Lead times, late deliveries and starting stock are
simulated (`sim_`), so levels depend on them and comparisons between options hold more firmly.

    python -m src.sop_options

Writes plain CSV files to `outputs/sop/`.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import inventory_inputs as ii
from src import inventory_sim as sim

OUT = config.OUTPUTS / "sop"
SERVICE_SWEEP = (0.90, 0.95, 0.97, 0.98, 0.99, 0.995)
LATE_SHARES = (1.0, 0.5, 0.0)           # the share of simulated late deliveries that still happen
NOTICE_WEEKS = (1, 2, 4, 8)             # weeks before planners raise the forecast to match demand 20% higher
CALENDAR_WEEKS = (4, 8, 12)
RUN_RATE_WEEKS = 12                     # the supply reference is the average of the last 12 weeks of sales
WINDOW_FOR_GROUP = {g: v["sim_lead_time_weeks"] + ii.REVIEW_WEEKS for g, v in ii.LEAD_GROUPS.items()}


def recent_run_rate(items: pd.DataFrame, weeks: int = RUN_RATE_WEEKS) -> pd.DataFrame:
    """Average weekly units sold per item over the last `weeks` complete weeks up to the forecast origin.

    Only the store and item series that the production forecast covers are counted, so the run rate and the forecast
    describe the same shelves.
    """
    con = duckdb.connect()
    con.register("items", items[["item_nbr"]])
    path = (config.PROCESSED / "weekly_demand.parquet").as_posix()
    fpath = (config.PROCESSED / "forecast_next12.parquet").as_posix()
    df = con.execute(f"""
        with covered as (select distinct store_nbr, item_nbr from '{fpath}'),
             w as (select d.week_start, d.item_nbr, sum(d.units) as units from '{path}' d
                   join covered c on c.store_nbr = d.store_nbr and c.item_nbr = d.item_nbr where d.units is not null group by 1, 2),
             last as (select distinct week_start from w order by week_start desc limit {weeks})
        select item_nbr, sum(units) / {weeks} as run_rate_units
        from w where item_nbr in (select item_nbr from items) and week_start in (select week_start from last)
        group by 1""").df()
    return items[["item_nbr"]].merge(df, on="item_nbr", how="left").fillna({"run_rate_units": 0.0})


def thin_delays(delay: np.ndarray, share: float, seed: int = ii.SEED + 1) -> np.ndarray:
    """Keep each simulated late delivery with probability `share`. 1 leaves them as they are and 0 removes them all."""
    if share >= 1.0:
        return delay
    keep = np.random.default_rng(seed).random(delay.shape, dtype=np.float32) < share
    return (delay * keep).astype(delay.dtype)


def factor_for_service(inputs: dict, p: float):
    """Safety stock factor by replenishment window when every item is held to service level `p`."""
    n = len(inputs["items"])

    def factor_for(window: np.ndarray) -> np.ndarray:
        return inputs["table"].factor_matrix(inputs["xyz"], window, np.full(n, p), inputs["promoted"][:, None])[:, 0]
    return factor_for


def option_row(group: str, option: str, sc: sim.Scenario, out: dict, F: np.ndarray, run_rate: float) -> dict:
    """One option: what it fills, what it holds, and what it asks of supply."""
    base = sim.scenario_summary(sc, out, F)
    orders = out["ordered"].sum(axis=0)
    first4 = orders[:4].mean()
    return {"ask": group, "option": option, "fill_rate_pct": base["fill_rate_pct"], "lost_units": base["lost_units"],
            "lost_units_pct_of_demand": base["lost_units_pct_of_demand"], "safety_stock_units": base["safety_stock_units"],
            "average_stock_weeks_of_cover": base["average_stock_weeks_of_cover"], "units_ordered_12_weeks": base["units_ordered_12_weeks"],
            "orders_vs_run_rate_pct": 100 * (orders.mean() / run_rate - 1), "first_4_weeks_orders_vs_run_rate_pct": 100 * (first4 / run_rate - 1),
            "peak_week": int(orders.argmax()) + 1, "peak_week_orders_vs_run_rate_pct": 100 * (orders.max() / run_rate - 1)}


def run_options(inputs: dict, run_rate: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every new run. Returns the option table and the weekly orders of each option."""
    items, F = inputs["items"], inputs["F"]
    args = (items, F)
    rest = (inputs["on_hand0"], inputs["pipeline0"], inputs["ratio"])
    delay = inputs["delay"]
    rows, weekly = [], []

    def go(group: str, option: str, sc: sim.Scenario, factor_for=None, dly=None) -> None:
        out = sim.run_scenario(sc, *args, factor_for or inputs["factor_for"], *rest, dly if dly is not None else delay)
        rows.append(option_row(group, option, sc, out, F, run_rate))
        for w, v in enumerate(out["ordered"].sum(axis=0), start=1):
            weekly.append({"ask": group, "option": option, "week": w, "orders_units": float(v)})

    for p in SERVICE_SWEEP:
        go("Service target", f"{p:.1%} for every item".replace(".0%", "%"), sim.Scenario(f"service {p}"), factor_for_service(inputs, p))
    for share in LATE_SHARES:
        label = {1.0: "Late deliveries as simulated", 0.5: "Late deliveries halved", 0.0: "No late deliveries"}[share]
        go("Supplier delivery", label, sim.Scenario(label), dly=thin_delays(delay, share))
    for wk in NOTICE_WEEKS:
        go("Reaction speed", f"Demand 20% higher, noticed after {wk} week{'s' if wk > 1 else ''}", sim.Scenario(f"notice {wk}", demand_multiplier=1.2, notice_week=wk))
    go("Reaction speed", "Demand 20% higher, not noticed", sim.Scenario("not noticed", demand_multiplier=1.2))
    return pd.DataFrame(rows), pd.DataFrame(weekly)


def stock_to_match(options: pd.DataFrame, target_lost_pct: float) -> float:
    """Safety stock on the service sweep that gives a lost share equal to `target_lost_pct`, read off by straight lines."""
    sweep = options[options.ask == "Service target"].sort_values("safety_stock_units")
    x, y = sweep.safety_stock_units.to_numpy(), sweep.lost_units_pct_of_demand.to_numpy()
    order = np.argsort(-y)                                  # np.interp wants an increasing x, so interpolate on the lost share
    return float(np.interp(target_lost_pct, y[order][::-1], x[order][::-1]))


def calendar_lock_table(risk: pd.DataFrame, net: pd.DataFrame) -> pd.DataFrame:
    """Safety stock saved if the promotion calendar is locked 4, 8 or 12 weeks ahead, by lead time group.

    The saving is the Phase 5 share for the group's replenishment window. A 2 week window needs no calendar beyond the
    plan it already has (the measured 0% to 5% there is noise), so fresh items are taken at zero. It is an upper bound,
    because the backtest promotions ran exactly as agreed.
    """
    stock = risk.groupby("lead_group").safety_stock_units.sum()
    rows = []
    for wk in CALENDAR_WEEKS:
        saved = {}
        for g, window in WINDOW_FOR_GROUP.items():
            pct = 0.0
            if window > ii.PLAN_WEEKS:
                pct = float(net[(net.window_weeks == window) & (net.plan_known_weeks == wk)].net_saving_vs_two_weeks_pct.iloc[0])
            saved[g] = stock.get(g, 0.0) * pct / 100
        rows.append({"calendar_locked_weeks_ahead": wk, **{f"saved_{g}": v for g, v in saved.items()},
                     "saved_units": sum(saved.values()), "safety_stock_units": stock.sum(),
                     "saved_pct_of_safety_stock": 100 * sum(saved.values()) / stock.sum()})
    return pd.DataFrame(rows)


def watchlist_coverage(risk: pd.DataFrame, queue: pd.DataFrame, sizes=(50, 100, 150, 200)) -> pd.DataFrame:
    """What the Phase 4 queue, the Phase 5 stockout list and the two together cover. Shares of expected lost units and of units at stake."""
    total_lost = risk.expected_lost_units.sum()
    q_items = set(queue.item_nbr)
    stake = queue.set_index("item_nbr").units_at_stake
    ranked = risk.sort_values("expected_lost_units", ascending=False).item_nbr.tolist()
    rows = [{"list": "Planner queue (top 100)", "items": len(q_items), "overlap_with_queue": len(q_items),
             "share_of_expected_lost_units_pct": 100 * risk[risk.item_nbr.isin(q_items)].expected_lost_units.sum() / total_lost}]
    for n in sizes:
        top = set(ranked[:n])
        both = q_items | top
        rows.append({"list": f"Stockout list (top {n})", "items": n, "overlap_with_queue": len(q_items & top),
                     "share_of_expected_lost_units_pct": 100 * risk[risk.item_nbr.isin(top)].expected_lost_units.sum() / total_lost})
        rows.append({"list": f"Queue plus stockout list (top {n})", "items": len(both), "overlap_with_queue": len(q_items & top),
                     "share_of_expected_lost_units_pct": 100 * risk[risk.item_nbr.isin(both)].expected_lost_units.sum() / total_lost})
    return pd.DataFrame(rows)


def supply_by_family(plan: pd.DataFrame, risk: pd.DataFrame, run_rate_item: pd.DataFrame) -> pd.DataFrame:
    """Base case orders by week and family against the run rate of the last 12 weeks. Weeks 1 and 2 lean on simulated starting stock."""
    fam = risk[["item_nbr", "family"]]
    p = plan.merge(fam, on="item_nbr")
    weekly = p.groupby(["family", "week"]).agg(forecast_units=("forecast", "sum"), orders_units=("planned_shipment_units", "sum")).reset_index()
    rr = run_rate_item.merge(fam, on="item_nbr").groupby("family").run_rate_units.sum().rename("run_rate_units")
    weekly = weekly.merge(rr, on="family")
    weekly["forecast_vs_run_rate_pct"] = 100 * (weekly.forecast_units / weekly.run_rate_units - 1)
    weekly["orders_vs_run_rate_pct"] = 100 * (weekly.orders_units / weekly.run_rate_units - 1)
    return weekly


def family_summary(weekly: pd.DataFrame) -> pd.DataFrame:
    """Twelve weeks by family: demand plan and base case orders against the run rate, and the weeks the plan runs highest."""
    g = weekly.groupby("family").agg(run_rate_units_per_week=("run_rate_units", "first"), forecast_12_weeks=("forecast_units", "sum"),
                                     orders_12_weeks=("orders_units", "sum")).reset_index()
    ref = 12 * g.run_rate_units_per_week
    g["forecast_vs_run_rate_pct"] = 100 * (g.forecast_12_weeks / ref - 1)
    g["orders_vs_run_rate_pct"] = 100 * (g.orders_12_weeks / ref - 1)
    peak = weekly.loc[weekly.groupby("family").forecast_vs_run_rate_pct.idxmax(), ["family", "week", "forecast_vs_run_rate_pct"]]
    peak.columns = ["family", "highest_forecast_week", "highest_forecast_week_vs_run_rate_pct"]
    return g.merge(peak, on="family").sort_values("run_rate_units_per_week", ascending=False)


def ask_summary(options: pd.DataFrame, weekly: pd.DataFrame, phase5: pd.DataFrame, orders_by: pd.DataFrame) -> pd.DataFrame:
    """Every option on the same terms: lost share, stock and supply, each against its own reference.

    Service and delivery options are read against the base case. Reaction speed options are read against demand 20% higher
    that nobody notices, because the demand is higher in all of them. Lead time scenarios are read against the base case.
    """
    base_wk = weekly[(weekly.ask == "Supplier delivery") & (weekly.option == "Late deliveries as simulated")].set_index("week").orders_units
    base = options[options.option == "Late deliveries as simulated"].iloc[0]
    blind = options[options.option == "Demand 20% higher, not noticed"].iloc[0]
    blind_wk = weekly[weekly.option == "Demand 20% higher, not noticed"].set_index("week").orders_units
    rows = []
    for _, r in options.iterrows():
        wk = weekly[(weekly.ask == r.ask) & (weekly.option == r.option)].set_index("week").orders_units
        ref, ref_wk = (blind, blind_wk) if r.ask == "Reaction speed" else (base, base_wk)
        rows.append({"ask": r.ask, "option": r.option, "fill_rate_pct": r.fill_rate_pct, "lost_units_pct_of_demand": r.lost_units_pct_of_demand,
                     "lost_share_change_points": r.lost_units_pct_of_demand - ref.lost_units_pct_of_demand,
                     "units_recovered_vs_reference": ref.lost_units - r.lost_units, "safety_stock_units": r.safety_stock_units,
                     "safety_stock_change_units": r.safety_stock_units - ref.safety_stock_units,
                     "extra_orders_12_weeks": wk.sum() - ref_wk.sum(), "extra_orders_first_4_weeks": wk.iloc[:4].sum() - ref_wk.iloc[:4].sum()})
    b5 = phase5[phase5.scenario == "Base case"].iloc[0]
    for _, r in phase5[phase5.scenario.str.startswith("Lead times")].iterrows():
        rows.append({"ask": "Lead time change", "option": r.scenario, "fill_rate_pct": r.fill_rate_pct,
                     "lost_units_pct_of_demand": r.lost_units_pct_of_demand,
                     "lost_share_change_points": r.lost_units_pct_of_demand - b5.lost_units_pct_of_demand, "units_recovered_vs_reference": np.nan,
                     "safety_stock_units": r.safety_stock_units, "safety_stock_change_units": r.safety_stock_units - b5.safety_stock_units,
                     "extra_orders_12_weeks": orders_by.loc[r.scenario].sum() - orders_by.loc["Base case"].sum(),
                     "extra_orders_first_4_weeks": orders_by.loc[r.scenario].iloc[:4].sum() - orders_by.loc["Base case"].iloc[:4].sum()})
    return pd.DataFrame(rows)


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = sim.build_inputs()
    items = inputs["items"]
    run_rate_item = recent_run_rate(items)
    run_rate = float(run_rate_item.run_rate_units.sum())
    options, weekly = run_options(inputs, run_rate)

    inv = config.OUTPUTS / "inventory"
    risk = pd.read_csv(inv / "stockout_risk_by_item.csv", keep_default_na=False)
    risk["planner_queue_rank"] = pd.to_numeric(risk.planner_queue_rank, errors="coerce")
    plan = pd.read_csv(inv / "shipment_plan_next12.csv")
    by_week = pd.read_csv(inv / "scenario_by_week.csv")
    summary = pd.read_csv(inv / "scenario_summary.csv")
    queue = pd.read_csv(config.OUTPUTS / "planner" / "planner_queue_next2weeks.csv")
    net = pd.read_csv(inv / "calendar_value_net.csv")

    # the Phase 5 scenarios, with the supply they ask for
    lead = summary[summary.kind == "scenario"].set_index("scenario")
    orders_by = by_week.groupby(["scenario", "week"]).orders_units.sum().unstack().loc[lead.index]
    phase5 = pd.DataFrame({"scenario": lead.index, "fill_rate_pct": lead.fill_rate_pct, "lost_units_pct_of_demand": lead.lost_units_pct_of_demand,
                           "safety_stock_units": lead.safety_stock_units, "units_ordered_12_weeks": lead.units_ordered_12_weeks,
                           "orders_vs_run_rate_pct": 100 * (orders_by.mean(axis=1) / run_rate - 1),
                           "peak_week_orders_vs_run_rate_pct": 100 * (orders_by.max(axis=1) / run_rate - 1)}).reset_index(drop=True)

    late_half = float(options.loc[options.option == "Late deliveries halved", "lost_units_pct_of_demand"].iloc[0])
    base_lost = float(options.loc[options.option == "Late deliveries as simulated", "lost_units_pct_of_demand"].iloc[0])
    base_stock = float(options.loc[options.option == "Late deliveries as simulated", "safety_stock_units"].iloc[0])
    equiv = stock_to_match(options, late_half)
    stock_equiv = pd.DataFrame([{"change": "Halve simulated late deliveries", "lost_share_before_pct": base_lost, "lost_share_after_pct": late_half,
                                 "safety_stock_to_match_units": equiv, "extra_safety_stock_units": equiv - base_stock}])

    calendar = calendar_lock_table(risk, net)
    coverage = watchlist_coverage(risk, queue)
    family = supply_by_family(plan, risk, run_rate_item)
    totals = weekly_totals(plan, by_week, run_rate)
    family_weeks = family
    family = family_summary(family_weeks)
    asks = ask_summary(options, weekly, phase5, orders_by)

    options.round(3).to_csv(OUT / "option_runs.csv", index=False)
    weekly.round(1).to_csv(OUT / "option_orders_by_week.csv", index=False)
    phase5.round(3).to_csv(OUT / "phase5_scenarios_supply.csv", index=False)
    stock_equiv.round(1).to_csv(OUT / "supplier_delivery_stock_equivalent.csv", index=False)
    calendar.round(1).to_csv(OUT / "calendar_lock_saving.csv", index=False)
    coverage.round(2).to_csv(OUT / "planner_and_stockout_coverage.csv", index=False)
    family_weeks.round(2).to_csv(OUT / "supply_requirement_by_family_week.csv", index=False)
    family.round(2).to_csv(OUT / "supply_requirement_by_family.csv", index=False)
    asks.round(3).to_csv(OUT / "ask_summary.csv", index=False)
    totals.round(2).to_csv(OUT / "supply_requirement_by_week.csv", index=False)
    return {"options": options, "phase5": phase5, "stock_equiv": stock_equiv, "calendar": calendar, "coverage": coverage,
            "family": family, "totals": totals, "run_rate": run_rate, "asks": asks}


def weekly_totals(plan: pd.DataFrame, by_week: pd.DataFrame, run_rate: float) -> pd.DataFrame:
    """Demand plan and base case orders by week, with the run rate of the last 12 weeks as the reference."""
    w = plan.groupby(["week", "week_start"]).agg(forecast_units=("forecast", "sum"), orders_units=("planned_shipment_units", "sum"),
                                                  expected_stock_units=("expected_stock_at_week_end", "sum")).reset_index()
    w["run_rate_units"] = run_rate
    w["forecast_vs_run_rate_pct"] = 100 * (w.forecast_units / run_rate - 1)
    w["orders_vs_run_rate_pct"] = 100 * (w.orders_units / run_rate - 1)
    return w


def main() -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    out = run()
    print(f"run rate of the last {RUN_RATE_WEEKS} weeks: {out['run_rate']:,.0f} units a week")
    print(out["options"].round(2).to_string(index=False))
    print(out["stock_equiv"].round(1).to_string(index=False))
    print(out["calendar"].round(1).to_string(index=False))
    print(out["coverage"].round(1).to_string(index=False))
    print(out["totals"].round(1).to_string(index=False))
    print(out["asks"].round(2).to_string(index=False))
    print(out["family"].round(1).head(12).to_string(index=False))


if __name__ == "__main__":
    main()
