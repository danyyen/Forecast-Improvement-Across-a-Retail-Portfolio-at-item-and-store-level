"""Build the tables the Power BI cockpit loads, in a star shape, in powerbi/data/.

    python -m src.powerbi_export

Every table is built from results already saved in outputs/ or data/processed/.
Nothing is re-modelled here. The one new aggregation is the weekly sales
history by category, summed from the cleaned weekly table.

Naming: dim_* tables describe things (items, categories, weeks) and fact_*
tables hold numbers. Category names are upper case in every table so a
relationship on `family` matches exactly.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi" / "data"
HISTORY_FROM = "2015-06-08"        # start of the clean window used in Phase 1


def _read(path: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / path)


def _upper_family(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["family"] = df["family"].str.upper().str.replace(", ", ",", regex=False)
    return df


def build_dim_item() -> pd.DataFrame:
    seg = _read("outputs/item_segments.csv")
    risk = _read("outputs/inventory/stockout_risk_by_item.csv")[["item_nbr", "lead_group"]]
    keep = ["item_nbr", "family", "perishable", "abc", "xyz", "promo_class", "seasonal_class", "treatment", "run_rate_year"]
    dim = seg[keep].merge(risk, on="item_nbr", how="left")
    dim["lead_group"] = dim["lead_group"].fillna("not in the 12 week plan")
    dim["in_forecast"] = dim["item_nbr"].isin(_read("outputs/forecast_item_next12.csv")["item_nbr"].unique())
    return dim.sort_values("item_nbr").reset_index(drop=True)


def build_dim_family() -> pd.DataFrame:
    names = _read("outputs/sop/supply_requirement_by_family.csv")["family"]
    out = pd.DataFrame({"family": names.str.upper().str.replace(", ", ",", regex=False), "family_name": names})
    return out.sort_values("family").reset_index(drop=True)


def build_dim_week() -> pd.DataFrame:
    weeks = pd.date_range(HISTORY_FROM, "2017-10-30", freq="7D")
    last_history = pd.Timestamp("2017-08-07")
    dim = pd.DataFrame({"week_start": weeks})
    dim["period"] = ["History" if w <= last_history else "Forecast" for w in weeks]
    dim["forecast_week"] = [0 if w <= last_history else int((w - last_history).days // 7) for w in weeks]
    dim["year"] = dim.week_start.dt.year
    dim["month_number"] = dim.week_start.dt.month
    dim["month"] = dim.week_start.dt.strftime("%b %Y")
    return dim


def build_fact_history_family_week() -> pd.DataFrame:
    con = duckdb.connect()
    items = _read("outputs/forecast_item_next12.csv")[["item_nbr", "family"]].drop_duplicates()
    con.register("items", items)
    sql = f"""
        select w.week_start::date as week_start, upper(i.family) as family, sum(w.units) as units
        from read_parquet('{(ROOT / 'data/processed/weekly_demand.parquet').as_posix()}') w
        join items i using (item_nbr)
        where w.week_start >= date '{HISTORY_FROM}' and w.units is not null
        group by 1, 2 order by 1, 2
    """
    return con.execute(sql).df()


def build_fact_forecast() -> pd.DataFrame:
    f = _read("outputs/forecast_item_next12.csv")
    return f[["item_nbr", "week_start", "horizon", "forecast", "low", "high"]]


def build_fact_shipment_plan() -> pd.DataFrame:
    return _read("outputs/inventory/shipment_plan_next12.csv")


def build_fact_stockout_risk() -> pd.DataFrame:
    r = _read("outputs/inventory/stockout_risk_by_item.csv")
    return r.drop(columns=["family", "abc", "xyz", "treatment", "lead_group"])


def build_fact_planner_queue() -> pd.DataFrame:
    q = _read("outputs/planner/planner_queue_next2weeks.csv")
    return q.drop(columns=["family", "abc", "treatment"])


def build_fact_item_accuracy() -> pd.DataFrame:
    a = _read("outputs/item_forecast_accuracy.csv")
    a = a.drop(columns=["family", "abc", "treatment", "perishable"])
    a["abs_error_units"] = a["wape"] * a["units_scored"]
    a["signed_error_units"] = a["bias"] * a["units_scored"]
    return a


def build_fact_item_horizon_accuracy() -> pd.DataFrame:
    """Full backtest error for each item and each week ahead, so accuracy by weeks ahead
    can follow the filters and agree with the item accuracy table."""
    z = np.load(ROOT / "data" / "processed" / "backtest" / "full_item_level.npz")
    actual, forecast = z["actual"], z["forecast"]          # items x forecast dates x weeks ahead
    items, _, horizons = actual.shape
    out = pd.DataFrame({
        "item_nbr": np.repeat(z["item_ids"], horizons),
        "weeks_ahead": np.tile(np.arange(1, horizons + 1), items),
        "units_scored": actual.sum(axis=1).ravel(),
        "abs_error_units": np.abs(forecast - actual).sum(axis=1).ravel(),
        "signed_error_units": (forecast - actual).sum(axis=1).ravel(),
    })
    scored_items = out.groupby("item_nbr").units_scored.transform("sum") > 0    # same items as the item accuracy table
    return out[scored_items].round(4).reset_index(drop=True)


def build_fact_backtest_by_cycle() -> pd.DataFrame:
    """For each item and each backtest forecast date, what sold in the next 12 weeks against what was
    forecast. Lets the cockpit show whether the forecast ran low or high at each past planning cycle."""
    from src.backtest import ORIGINS
    z = np.load(ROOT / "data" / "processed" / "backtest" / "full_item_level.npz")
    actual, forecast = z["actual"], z["forecast"]          # items x forecast dates x weeks ahead
    items, cycles, _ = actual.shape
    out = pd.DataFrame({
        "item_nbr": np.repeat(z["item_ids"], cycles),
        "forecast_date": np.tile(pd.to_datetime(ORIGINS).strftime("%Y-%m-%d"), items),
        "actual_units": actual.sum(axis=2).ravel(),
        "forecast_units": forecast.sum(axis=2).ravel(),
        "abs_error_units": np.abs(forecast - actual).sum(axis=2).ravel(),
    })
    scored = out.groupby("item_nbr").actual_units.transform("sum") > 0       # same items as the item accuracy table
    return out[scored].round(4).reset_index(drop=True)


FIRST_FORECAST_WEEK = pd.Timestamp("2017-08-14")


def _add_week_start(df: pd.DataFrame) -> pd.DataFrame:
    """Tables that count weeks 1 to 12 get the date too, so they join to dim_week."""
    df = df.copy()
    df["week_start"] = (FIRST_FORECAST_WEEK + pd.to_timedelta((df["week"] - 1) * 7, unit="D")).dt.strftime("%Y-%m-%d")
    return df


def build_fact_family_supply() -> pd.DataFrame:
    return _add_week_start(_upper_family(_read("outputs/sop/supply_requirement_by_family_week.csv")))


def passthrough() -> dict[str, pd.DataFrame]:
    """Small tables that load as they are."""
    return {
        "fact_supply_by_week": _read("outputs/sop/supply_requirement_by_week.csv"),
        "fact_asks": _read("outputs/sop/ask_summary.csv"),
        "fact_option_runs": _read("outputs/sop/option_runs.csv"),
        "fact_option_orders_by_week": _add_week_start(_read("outputs/sop/option_orders_by_week.csv")),
        "fact_calendar_lock": _read("outputs/sop/calendar_lock_saving.csv"),
        "fact_list_coverage": _read("outputs/sop/planner_and_stockout_coverage.csv"),
        "fact_scenarios": _read("outputs/inventory/scenario_summary.csv"),
        "fact_scenarios_by_week": _read("outputs/inventory/scenario_by_week.csv"),
        "fact_service_curve": _read("outputs/inventory/service_curve.csv"),
        "fact_forecast_accuracy_by_horizon": _read("outputs/profile/forecast_accuracy.csv"),
        "fact_forecast_value_added": _read("outputs/promo/forecast_value_added.csv"),
        "fact_promo_uplift": _read("outputs/promo/uplift_by_group.csv"),
        "fact_promo_split_weekly": _read("outputs/promo/forecast_split_weekly.csv"),
        "fact_sim_assumptions": _read("outputs/inventory/sim_assumptions.csv"),
        "fact_break_even": _read("outputs/sop/break_even_ratios.csv"),
        "fact_sensitivity": _read("outputs/sop/sensitivity_summary.csv").drop(columns=["target_per_unit_won_back_95_to_99"], errors="ignore"),
        "fact_order_lots": _read("outputs/inventory/order_lot_test.csv"),
        "fact_forecast_scores_scaled": _read("outputs/profile/forecast_scores_scaled.csv"),
        "fact_forecast_scores_ranges": _read("outputs/profile/forecast_scores_ranges.csv"),
    }


def check_keys(tables: dict[str, pd.DataFrame]) -> list[str]:
    """Every key in a fact table must exist in its dimension. Returns the problems found."""
    problems = []
    items = set(tables["dim_item"].item_nbr)
    fams = set(tables["dim_family"].family)
    weeks = set(tables["dim_week"].week_start.astype(str).str[:10])
    for name, df in tables.items():
        if not name.startswith("fact_"):
            continue
        if "item_nbr" in df and not set(df.item_nbr) <= items:
            problems.append(f"{name}: item_nbr missing from dim_item")
        if "family" in df and not set(df.family) <= fams:
            problems.append(f"{name}: family missing from dim_family")
        if "week_start" in df and not set(df.week_start.astype(str).str[:10]) <= weeks:
            problems.append(f"{name}: week_start missing from dim_week")
    return problems


def build_all() -> dict[str, pd.DataFrame]:
    tables = {
        "dim_item": build_dim_item(),
        "dim_family": build_dim_family(),
        "dim_week": build_dim_week(),
        "fact_history_family_week": build_fact_history_family_week(),
        "fact_forecast": build_fact_forecast(),
        "fact_shipment_plan": build_fact_shipment_plan(),
        "fact_stockout_risk": build_fact_stockout_risk(),
        "fact_planner_queue": build_fact_planner_queue(),
        "fact_item_accuracy": build_fact_item_accuracy(),
        "fact_item_horizon_accuracy": build_fact_item_horizon_accuracy(),
        "fact_backtest_by_cycle": build_fact_backtest_by_cycle(),
        "fact_supply_by_family_week": build_fact_family_supply(),
    }
    tables.update(passthrough())
    return tables


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tables = build_all()
    problems = check_keys(tables)
    if problems:
        raise SystemExit("Key check failed:\n" + "\n".join(problems))
    manifest = {}
    for name, df in tables.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        manifest[name] = {"rows": int(len(df)), "columns": list(df.columns)}
        print(f"{name:36s} {len(df):>9,} rows {len(df.columns):>3} columns")
    (OUT / "_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print("Key check passed. Files are in", OUT)


if __name__ == "__main__":
    main()
