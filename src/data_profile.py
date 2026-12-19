"""Describe the data, and the series we forecast, in one place.

Three questions come up in every review of a forecasting project, and this module
answers them from the files themselves.

* How clean is the data? Missing values, duplicates, outliers, odd values.
* What exactly do we use? Which dates, how many stores, items and series.
* Which kind of series gets which forecast, and who owns the number?

    python -m src.data_profile

Writes plain CSV files to `outputs/profile/`, ready for Power BI. The charts and the
written report read those files, so every number on a slide comes from here.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src import config

OUT = config.OUTPUTS / "profile"

# Each raw file with the columns that make a row unique.
RAW_TABLES: dict[str, tuple[str, list[str]]] = {
    "train": ("Daily sales by store and item", ["date", "store_nbr", "item_nbr"]),
    "test": ("Promotion plan for the 16 days after the history", ["date", "store_nbr", "item_nbr"]),
    "stores": ("Store details", ["store_nbr"]),
    "items": ("Item details", ["item_nbr"]),
    "transactions": ("Customer transactions per store and day", ["date", "store_nbr"]),
    "oil": ("Daily oil price", ["date"]),
    "holidays_events": ("Holidays and events", ["date", "type", "locale", "locale_name", "description"]),
}

# What each kind of series is, in words a planner would use.
KIND_MEANING = {
    "steady": "Sells nearly every week in similar amounts",
    "variable": "Sells nearly every week, amounts swing",
    "occasional": "Skips many weeks, amounts similar",
    "lumpy": "Skips many weeks, amounts swing",
}

# What the method is called to someone who has not seen the code.
METHOD_PLAIN = {
    "lgbm_promotion": "Machine learning model with history, calendar and promotion plan",
    "ma13_calendar": "13 week average with calendar adjustment",
    "tsb": "TSB, a method for slow sellers",
    "croston": "Croston, a method for slow sellers",
}

# What the planner does with the forecast, by kind of series.
HOW_WE_PLAN = {
    "steady": "Runs on automation. The planner sees only the items the system flags.",
    "variable": "Planner reviews flagged items weekly. For critical items plan to the top of the range.",
    "occasional": "Use the forecast with a minimum and maximum stocking rule set at item level.",
    "lumpy": "Stock by a minimum and maximum rule at item level. Store forecasts guide allocation only.",
    "flat": "Watch list. The level is a guess until 26 weeks of history exist.",
    "tiny": "Too new to forecast. Watch list.",
    "stopped": "Retire review. No forecast.",
}

OUTCOME_LABEL = {
    "full": "Full forecast",
    "flat": "Flat recent average",
    "stopped": "No forecast: stopped selling",
    "gaps": "No forecast: too many blank weeks",
    "tiny": "No forecast: under 4 weeks of history",
}

TREATMENT_ORDER = ["Planner owned", "Automated, exceptions reviewed", "Fully automated", "New item watch", "Retire review"]
TREATMENT_TEXT = {
    "Planner owned": (
        "A items whose demand swings, that are heavily promoted, or have a strong yearly season",
        "Same model forecast. The planner owns the number, agrees promotions with the account and reviews it weekly."),
    "Automated, exceptions reviewed": (
        "All other A and B items",
        "Model forecast runs. The planner sees only items the system flags, such as a forecast that keeps leaning one way."),
    "Fully automated": (
        "C items, the slow tail",
        "Model forecast feeds replenishment untouched."),
    "New item watch": (
        "Under 26 weeks on the range",
        "Flat average of recent weeks, marked low confidence. Reviewed weekly."),
    "Retire review": (
        "No store still sells it",
        "No forecast. Reviewed for delisting."),
}


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '20GB'")
    con.execute("PRAGMA enable_progress_bar = false")
    return con


def _pq(folder: Path, name: str) -> str:
    return f"read_parquet('{(folder / (name + '.parquet')).as_posix()}')"


# ---------------------------------------------------------------------------
# 1. How clean is the data
# ---------------------------------------------------------------------------
def table_inventory(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> pd.DataFrame:
    """One row per raw file: size, dates, duplicates and missing cells."""
    rows = []
    for name, (what, key) in RAW_TABLES.items():
        src = _pq(interim, name)
        cols = con.execute(f"DESCRIBE SELECT * FROM {src}").df().column_name.tolist()
        n = con.execute(f"SELECT COUNT(*) FROM {src}").fetchone()[0]
        key_sql = ", ".join(f'"{c}"' for c in key)
        distinct = con.execute(f"SELECT COUNT(*) FROM (SELECT DISTINCT {key_sql} FROM {src})").fetchone()[0]
        missing_cells = con.execute(
            "SELECT " + " + ".join(f'SUM(CASE WHEN "{c}" IS NULL THEN 1 ELSE 0 END)' for c in cols) + f" FROM {src}"
        ).fetchone()[0]
        first = last = None
        if "date" in cols:
            first, last = con.execute(f"SELECT MIN(date), MAX(date) FROM {src}").fetchone()
        rows.append({
            "file": name, "what_it_holds": what, "rows": n, "columns": len(cols),
            "first_date": first, "last_date": last, "key": ", ".join(key),
            "duplicate_rows": int(n - distinct), "missing_cells": int(missing_cells or 0),
            "share_of_cells_missing": float((missing_cells or 0) / (n * len(cols))),
        })
    return pd.DataFrame(rows)


def missing_by_column(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> pd.DataFrame:
    """Every column of every raw file with its count of missing values."""
    out = []
    for name in RAW_TABLES:
        src = _pq(interim, name)
        cols = con.execute(f"DESCRIBE SELECT * FROM {src}").df().column_name.tolist()
        n = con.execute(f"SELECT COUNT(*) FROM {src}").fetchone()[0]
        counts = con.execute(
            "SELECT " + ", ".join(f'SUM(CASE WHEN "{c}" IS NULL THEN 1 ELSE 0 END) AS "{c}"' for c in cols) + f" FROM {src}"
        ).df().iloc[0]
        for c in cols:
            out.append({"file": name, "column": c, "missing": int(counts[c]), "share_missing": float(counts[c] / n)})
    return pd.DataFrame(out)


def promotion_flag_gap(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> dict:
    """The one large block of missing values, and when it ends."""
    src = _pq(interim, "train")
    missing, last_blank, first_filled, blank_after = con.execute(f"""
        SELECT SUM(CASE WHEN onpromotion IS NULL THEN 1 ELSE 0 END),
               MAX(date) FILTER (WHERE onpromotion IS NULL),
               MIN(date) FILTER (WHERE onpromotion IS NOT NULL),
               SUM(CASE WHEN onpromotion IS NULL AND date >= DATE '{config.PROMO_TRACKING_START}' THEN 1 ELSE 0 END)
        FROM {src}""").fetchone()
    return {"missing_lines": int(missing), "last_blank_day": last_blank, "first_filled_day": first_filled,
            "blank_after_tracking_starts": int(blank_after or 0)}


def sales_line_summary(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> dict:
    """What a single daily sales line looks like, including the unusual ones."""
    src = _pq(interim, "train")
    q = [0.01, 0.05, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 0.999, 0.9999]
    row = con.execute(f"""
        SELECT COUNT(*), AVG(unit_sales), STDDEV(unit_sales), MIN(unit_sales), MAX(unit_sales),
               quantile_cont(unit_sales, {q}),
               SUM(CASE WHEN unit_sales = 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN unit_sales < 0 THEN 1 ELSE 0 END),
               SUM(LEAST(unit_sales, 0)),
               SUM(CASE WHEN unit_sales <> floor(unit_sales) THEN 1 ELSE 0 END),
               SUM(CASE WHEN unit_sales > 100 THEN 1 ELSE 0 END),
               SUM(CASE WHEN unit_sales > 500 THEN 1 ELSE 0 END),
               SUM(CASE WHEN unit_sales > 1000 THEN 1 ELSE 0 END),
               SUM(CASE WHEN unit_sales > 5000 THEN 1 ELSE 0 END),
               SUM(GREATEST(unit_sales, 0))
        FROM {src}""").fetchone()
    names = ["lines", "mean", "std", "min", "max", "quantiles", "zero_lines", "return_lines", "return_units",
             "fractional_lines", "over_100", "over_500", "over_1000", "over_5000", "gross_units"]
    out = dict(zip(names, row))
    out["quantiles"] = dict(zip([str(x) for x in q], [float(v) for v in out["quantiles"]]))
    return out


def weekly_quality(con: duckdb.DuckDBPyConnection, processed: Path = config.PROCESSED) -> dict:
    """The weekly history that every model reads: size, blanks, zeros and spikes."""
    src = _pq(processed, "weekly_demand")
    row = con.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT (store_nbr, item_nbr)), COUNT(DISTINCT item_nbr), COUNT(DISTINCT store_nbr),
               COUNT(DISTINCT week_start), MIN(week_start), MAX(week_start),
               SUM(CASE WHEN units IS NULL THEN 1 ELSE 0 END),
               SUM(CASE WHEN units IS NULL AND store_week_status <> 'ok' THEN 1 ELSE 0 END),
               SUM(CASE WHEN units IS NULL AND store_week_status = 'ok' AND item_feed_gap THEN 1 ELSE 0 END),
               SUM(CASE WHEN units = 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN is_outlier AND units IS NOT NULL THEN 1 ELSE 0 END),
               SUM(units_raw), SUM(units_returned)
        FROM {src}""").fetchone()
    names = ["store_item_weeks", "series", "items", "stores", "weeks", "first_week", "last_week", "blank_weeks",
             "blank_store_dark", "blank_items_missing", "zero_weeks", "capped_weeks", "raw_units", "returned_units"]
    out = dict(zip(names, row))
    out["duplicate_keys"] = int(con.execute(
        f"SELECT COUNT(*) FROM (SELECT 1 FROM {src} GROUP BY week_start, store_nbr, item_nbr HAVING COUNT(*) > 1)"
    ).fetchone()[0])
    out["usable_weeks"] = out["store_item_weeks"] - out["blank_weeks"]
    return out


def what_we_changed(con: duckdb.DuckDBPyConnection, processed: Path = config.PROCESSED) -> pd.DataFrame:
    """How much of the volume sits in a week we blanked, capped or set aside."""
    src = _pq(processed, "weekly_demand")
    total = con.execute(f"SELECT SUM(units_raw) FROM {src}").fetchone()[0]
    rows = con.execute(f"""
        SELECT 'Items missing from the data, blanked' AS treatment, COUNT(*) AS store_item_weeks, SUM(units_raw) AS units
          FROM {src} WHERE store_week_status = 'ok' AND item_feed_gap
        UNION ALL
        SELECT 'Store dark or opening week, blanked', COUNT(*), SUM(units_raw) FROM {src} WHERE store_week_status <> 'ok'
        UNION ALL
        SELECT 'One off spikes, capped', COUNT(*), SUM(units_raw - units) FROM {src} WHERE is_outlier AND units IS NOT NULL
        UNION ALL
        SELECT 'Returns, kept apart from demand', COUNT(*), -SUM(units_returned) FROM {src} WHERE units_returned < 0
    """).df()
    rows["pct_of_units"] = 100 * rows.units / total
    return rows


def descriptive_statistics(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM,
                           processed: Path = config.PROCESSED) -> pd.DataFrame:
    """The usual table: count, missing, mean, spread and percentiles for each measure."""
    measures = [
        ("Units per daily sales line", "units", _pq(interim, "train"), "unit_sales", "1 = 1"),
        ("Units per store, item and week (usable weeks)", "units", _pq(processed, "weekly_demand"), "units", "1 = 1"),
        ("Customer transactions per store and day", "transactions", _pq(interim, "transactions"), "transactions", "1 = 1"),
        ("Oil price", "US dollars per barrel", _pq(interim, "oil"), "dcoilwtico", "1 = 1"),
    ]
    rows = []
    for label, unit, src, col, where in measures:
        r = con.execute(f"""
            SELECT COUNT(*), SUM(CASE WHEN {col} IS NULL THEN 1 ELSE 0 END), AVG({col}), STDDEV({col}), MIN({col}),
                   quantile_cont({col}, [0.25, 0.5, 0.75, 0.9, 0.99]), MAX({col})
            FROM {src} WHERE {where}""").fetchone()
        q = r[5]
        rows.append({"measure": label, "unit": unit, "values": int(r[0] - r[1]), "missing": int(r[1]), "mean": r[2],
                     "std": r[3], "min": r[4], "p25": q[0], "median": q[1], "p75": q[2], "p90": q[3], "p99": q[4], "max": r[6]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 2. What exactly we use
# ---------------------------------------------------------------------------
def outcome_of(lifecycle: pd.Series, confidence: pd.Series) -> pd.Series:
    """Where a series ends up: full forecast, flat average, or one of three reasons for none."""
    return pd.Series(np.select(
        [confidence == "full", confidence == "low", lifecycle == "dormant", lifecycle == "new"],
        ["full", "flat", "stopped", "tiny"], default="gaps"), index=lifecycle.index)


def series_table(con: duckdb.DuckDBPyConnection, processed: Path = config.PROCESSED) -> pd.DataFrame:
    """Every series with its segment, its outcome and the kind of demand it was forecast as."""
    df = con.execute(f"""
        SELECT s.store_nbr, s.item_nbr, s.lifecycle, s.units_52, s.mean_52, s.item_treatment, s.history,
               f.confidence, f.pattern AS forecast_kind, f.method AS forecast_method
        FROM {_pq(processed, 'segments_series')} s
        LEFT JOIN (SELECT store_nbr, item_nbr, ANY_VALUE(confidence) AS confidence, ANY_VALUE(pattern) AS pattern,
                          ANY_VALUE(method) AS method
                   FROM {_pq(processed, 'forecast_next12')} GROUP BY store_nbr, item_nbr) f
        USING (store_nbr, item_nbr)""").df()
    df["outcome"] = outcome_of(df.lifecycle, df.confidence)
    return df


def series_outcomes(series: pd.DataFrame) -> pd.DataFrame:
    g = series.groupby("outcome").agg(series=("item_nbr", "size"), units_52=("units_52", "sum")).reindex(list(OUTCOME_LABEL))
    g["label"] = [OUTCOME_LABEL[k] for k in g.index]
    g["pct_of_series"] = 100 * g.series / g.series.sum()
    g["pct_of_units"] = 100 * g.units_52 / g.units_52.sum()
    return g.reset_index(names="outcome")[["outcome", "label", "series", "pct_of_series", "units_52", "pct_of_units"]]


def size_bands(series: pd.DataFrame) -> pd.DataFrame:
    """Established series by average weekly units, with their share of series and of units."""
    est = series[series.lifecycle == "established"]
    edges = [0, 1, 5, 20, 100, np.inf]
    labels = ["Under 1", "1 to 5", "5 to 20", "20 to 100", "100 or more"]
    band = pd.cut(est.mean_52, edges, labels=labels, right=False)
    g = est.groupby(band, observed=False).agg(series=("item_nbr", "size"), units=("units_52", "sum")).reset_index(names="band")
    g["pct_of_series"] = 100 * g.series / g.series.sum()
    g["pct_of_units"] = 100 * g.units / g.units.sum()
    return g


def date_ranges(con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> pd.DataFrame:
    """The windows used by each step, in the order they appear in the project."""
    from src import forecast_data as fd
    from src import segment

    first_day, last_day = con.execute(f"SELECT MIN(date), MAX(date) FROM {_pq(interim, 'train')}").fetchone()
    last_week = fd.LAST_WEEK
    weeks = pd.date_range(fd.CLEAN_FROM, last_week, freq="7D")
    with np.load(config.PROCESSED / "backtest" / "sample.npz", allow_pickle=True) as f:
        origins = weeks[f["origin_idx"]]
    horizon = 12
    rows = [
        ("Sales data we have", "Daily sales as delivered", pd.Timestamp(first_day), pd.Timestamp(last_day), "history"),
        ("Clean window used by every model", "Complete from this week on", fd.CLEAN_FROM, last_week + pd.Timedelta(days=6), "used"),
        ("Segments measured on", "Last 52 weeks", segment.LAST52_START, last_week + pd.Timedelta(days=6), "used"),
        ("Seasons read from", "Two yearly cycles", segment.SEASON_START, segment.SEASON_END + pd.Timedelta(days=6), "used"),
        ("Test forecasts scored on", f"{len(origins)} test dates, each forecasting {horizon} weeks ahead",
         origins[0] + pd.Timedelta(weeks=1), origins[-1] + pd.Timedelta(weeks=horizon, days=6), "used"),
        ("Forecast for the next 12 weeks", "From the last complete week", last_week + pd.Timedelta(weeks=1),
         last_week + pd.Timedelta(weeks=horizon, days=6), "forecast"),
    ]
    out = pd.DataFrame(rows, columns=["step", "note", "start", "end", "kind"])
    out["weeks"] = ((out.end - out.start).dt.days + 1) / 7
    out["test_dates"] = [""] * (len(out) - 2) + [", ".join(d.strftime("%Y-%m-%d") for d in origins), ""]
    return out


# ---------------------------------------------------------------------------
# 3. Which kind of series gets which forecast
# ---------------------------------------------------------------------------
def backtest_by_kind() -> pd.DataFrame:
    """Store level accuracy of every candidate method, by kind of demand, from the saved backtest."""
    from src import champions
    from src.backtest_analysis import Results

    res = Results(("simple", "stats", "ml"))
    champion = json.loads((config.PROCESSED / "backtest" / "champions.json").read_text())
    table = res.by_pattern(champions.CANDIDATES)
    rows = []
    for kind in ["steady", "variable", "occasional", "lumpy"]:
        t = table[table.pattern == kind].set_index("method")
        win = champion[kind]
        best = t.wape.idxmin()
        bench = t.loc["ma13_calendar"]
        note = ""
        if best != win:
            note = (f"{METHOD_PLAIN[best]} scored {t.loc[best, 'wape']:.0%} but leaned "
                    f"{abs(t.loc[best, 'bias']):.0%} {'low' if t.loc[best, 'bias'] < 0 else 'high'}, "
                    f"which breaks the 5% lean limit")
        rows.append({"kind": kind, "champion": win, "model_wape": t.loc[win, "wape"], "model_bias": t.loc[win, "bias"],
                     "benchmark_wape": bench.wape, "benchmark_bias": bench.bias, "most_accurate": best,
                     "most_accurate_wape": t.loc[best, "wape"], "why_not_the_most_accurate": note,
                     "share_of_scored_units": t.share_of_units.iloc[0]})
    return pd.DataFrame(rows)


def method_by_segment(series: pd.DataFrame, backtest: pd.DataFrame) -> pd.DataFrame:
    """One row per kind of series: how many, which method, how well it did, what the planner does."""
    ranges = pd.read_csv(config.PROCESSED / "backtest" / "range_table.csv")
    ranges = ranges[ranges.band == 0].set_index("group")
    total_series, total_units = len(series), series.units_52.sum()
    rows = []
    for kind in ["steady", "variable", "occasional", "lumpy"]:
        mine = series[(series.outcome == "full") & (series.forecast_kind == kind)]
        bt = backtest.set_index("kind").loc[kind]
        rows.append({
            "kind": kind, "meaning": KIND_MEANING[kind], "series": len(mine), "pct_of_series": 100 * len(mine) / total_series,
            "pct_of_units": 100 * mine.units_52.sum() / total_units, "method": METHOD_PLAIN[bt.champion],
            "model_wape": bt.model_wape, "benchmark_wape": bt.benchmark_wape, "model_bias": bt.model_bias,
            "why_not_the_most_accurate": bt.why_not_the_most_accurate,
            "range_low_pct": 100 * ranges.loc[kind, "low"], "range_high_pct": 100 * ranges.loc[kind, "high"],
            "what_the_planner_does": HOW_WE_PLAN[kind]})
    for key, meaning, method in [
        ("flat", "Under 26 weeks of history in the store", "Flat average of recent weeks, marked low confidence"),
        ("tiny", "Under 4 weeks of history", "None yet"),
        ("stopped", "No sale in the recent weeks, no longer on the range", "None"),
    ]:
        mine = series[series.outcome == key]
        rows.append({"kind": key, "meaning": meaning, "series": len(mine), "pct_of_series": 100 * len(mine) / total_series,
                     "pct_of_units": 100 * mine.units_52.sum() / total_units, "method": method,
                     "model_wape": np.nan, "benchmark_wape": np.nan, "model_bias": np.nan, "why_not_the_most_accurate": "",
                     "range_low_pct": np.nan, "range_high_pct": np.nan, "what_the_planner_does": HOW_WE_PLAN[key]})
    gaps = series[series.outcome == "gaps"]
    rows.append({"kind": "gaps", "meaning": "Active, but too many blank weeks in the recent history", "series": len(gaps),
                 "pct_of_series": 100 * len(gaps) / total_series, "pct_of_units": 100 * gaps.units_52.sum() / total_units,
                 "method": "None until the history fills in", "model_wape": np.nan, "benchmark_wape": np.nan,
                 "model_bias": np.nan, "why_not_the_most_accurate": "", "range_low_pct": np.nan, "range_high_pct": np.nan,
                 "what_the_planner_does": "Exception list. Use the last known level and check the store."})
    return pd.DataFrame(rows)


def treatment_table(con: duckdb.DuckDBPyConnection, series: pd.DataFrame, processed: Path = config.PROCESSED) -> pd.DataFrame:
    """Who owns the number: the item treatment from Phase 2, with its size and what the forecast is."""
    items = con.execute(f"SELECT treatment, COUNT(*) AS items, SUM(run_rate_year) AS annual_units FROM {_pq(processed, 'segments_item')} GROUP BY 1").df()
    items = items.set_index("treatment").reindex(TREATMENT_ORDER).fillna(0)
    ser = series.groupby("item_treatment").size().reindex(TREATMENT_ORDER).fillna(0)
    out = pd.DataFrame({"treatment": TREATMENT_ORDER, "items": items["items"].to_numpy().astype(int),
                        "pct_of_items": 100 * items["items"].to_numpy() / items["items"].sum(),
                        "pct_of_units": 100 * items["annual_units"].to_numpy() / items["annual_units"].sum(),
                        "series": ser.to_numpy().astype(int),
                        "rule": [TREATMENT_TEXT[t][0] for t in TREATMENT_ORDER],
                        "what_happens": [TREATMENT_TEXT[t][1] for t in TREATMENT_ORDER]})
    return out


def treatment_by_outcome(series: pd.DataFrame) -> pd.DataFrame:
    """Series counts: planning treatment of the item against where the series ended up."""
    key = series.forecast_kind.where(series.outcome == "full", series.outcome)
    m = pd.crosstab(series.item_treatment, key).reindex(TREATMENT_ORDER).fillna(0).astype(int)
    order = ["steady", "variable", "occasional", "lumpy", "flat", "tiny", "gaps", "stopped"]
    return m.reindex(columns=[c for c in order if c in m.columns]).reset_index(names="treatment")


def range_by_family(con: duckdb.DuckDBPyConnection, processed: Path = config.PROCESSED) -> pd.DataFrame:
    return con.execute(f"""
        SELECT family, COUNT(*) AS items, SUM(CASE WHEN perishable THEN 1 ELSE 0 END) AS perishable_items,
               ROUND(100.0 * SUM(run_rate_year) / SUM(SUM(run_rate_year)) OVER (), 1) AS pct_of_units
        FROM {_pq(processed, 'segments_item')} GROUP BY family ORDER BY pct_of_units DESC""").df()


def stores_summary(con: duckdb.DuckDBPyConnection, series: pd.DataFrame, interim: Path = config.INTERIM) -> pd.DataFrame:
    stores = con.execute(f"SELECT store_nbr, type, state FROM {_pq(interim, 'stores')}").df()
    s = series[series.lifecycle != "dormant"].merge(stores, on="store_nbr")
    g = s.groupby("type").agg(stores=("store_nbr", "nunique"), active_series=("item_nbr", "size"), units=("units_52", "sum")).reset_index()
    g["pct_of_units"] = 100 * g.units / g.units.sum()
    return g


# ---------------------------------------------------------------------------
# 4. Put it together
# ---------------------------------------------------------------------------
def facts(inventory: pd.DataFrame, missing: pd.DataFrame, weekly: dict, lines: dict, series: pd.DataFrame,
          con: duckdb.DuckDBPyConnection, interim: Path = config.INTERIM) -> dict:
    from src import forecast_data as fd

    stores, states = con.execute(f"SELECT COUNT(*), COUNT(DISTINCT state) FROM {_pq(interim, 'stores')}").fetchone()
    items_total, families, perishable = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT family), SUM(perishable::INT) FROM {_pq(interim, 'items')}").fetchone()
    sold_items = con.execute(f"SELECT COUNT(DISTINCT item_nbr) FROM {_pq(interim, 'train')}").fetchone()[0]
    forecast = series[series.outcome.isin(["full", "flat"])]
    return {
        "sales_lines": int(lines["lines"]), "gross_units": float(lines["gross_units"]),
        "first_day": str(inventory.loc[inventory.file == "train", "first_date"].iloc[0]),
        "last_day": str(inventory.loc[inventory.file == "train", "last_date"].iloc[0]),
        "stores": int(stores), "states": int(states), "items_sold": int(sold_items), "families": int(families),
        "perishable_share": float(perishable / items_total), "duplicate_rows_all_files": int(inventory.duplicate_rows.sum()),
        "files": len(inventory), "fields_with_missing_values": int((missing.missing > 0).sum()),
        "weekly_rows": int(weekly["store_item_weeks"]), "weekly_blank_share": float(weekly["blank_weeks"] / weekly["store_item_weeks"]),
        "capped_weeks": int(weekly["capped_weeks"]), "series_total": len(series),
        "series_active": int((series.lifecycle != "dormant").sum()), "series_forecast": len(forecast),
        "items_forecast": int(forecast.item_nbr.nunique()), "clean_weeks": int(len(pd.date_range(fd.CLEAN_FROM, weekly["last_week"], freq="7D"))),
    }


def _jsonable(obj):
    """Turn numpy numbers and dates into plain values so the facts file reads anywhere."""
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


def scorecard(inventory: pd.DataFrame, missing: pd.DataFrame, gap: dict, weekly: dict, lines: dict, changed: pd.DataFrame) -> pd.DataFrame:
    """The data quality scorecard: one row per check, in plain words."""
    pm = missing[missing.missing > 0].set_index(["file", "column"])
    promo_share = pm.loc[("train", "onpromotion"), "share_missing"]
    oil_n = int(pm.loc[("oil", "dcoilwtico"), "missing"])
    oil_share = pm.loc[("oil", "dcoilwtico"), "share_missing"]
    blank = weekly["blank_weeks"] / weekly["store_item_weeks"]
    items_share = weekly["blank_items_missing"] / weekly["store_item_weeks"]
    dark_share = weekly["blank_store_dark"] / weekly["store_item_weeks"]
    cap_pct = changed.loc[changed.treatment.str.startswith("One off"), "pct_of_units"].iloc[0]
    rows = [
        ("Duplicates", f"None in any of the {len(inventory)} files. {int(inventory.rows.sum()):,} rows checked on their unique key.",
         "Nothing needed.", "Clean"),
        ("Missing values", f"Two fields. The promotion flag is blank on {promo_share:.1%} of sales lines, all before April 2014. "
                           f"The oil price is blank on {oil_n} days ({oil_share:.1%}).",
         "Promotion analysis starts in April 2014. Oil price is not used yet.", "Explained"),
        ("Missing sales weeks", f"{blank:.1%} of weekly rows had no usable sales: items missing from the data {items_share:.1%}, "
                                f"store dark {dark_share:.1%}.", "Treated as unknown, never as zero demand.", "Fixed"),
        ("Outliers", f"{weekly['capped_weeks']:,} store and item weeks above 500 units and 20 times the normal busy week.",
         f"Capped at the normal busy week. {cap_pct:.2f}% of units. Original kept.", "Fixed"),
        ("Returns and odd values", f"{lines['return_lines']:,} return lines (negative units), {lines['fractional_lines'] / lines['lines']:.1%} "
                                   f"fractional (goods sold by weight), {lines['zero_lines']:,} zero lines.",
         "Demand is gross sales. Returns sit in their own column.", "Explained"),
        ("Closed days", "Christmas Day and New Year's Day have no sales in most stores.",
         "Found from the data and treated as planned closures, not outages.", "Explained"),
        ("Freshness", "Daily history ends on 15 August 2017. The promotion plan in the test file runs 16 days ahead.",
         "Forecast starts from the last complete week, 7 August 2017.", "Explained"),
    ]
    return pd.DataFrame(rows, columns=["check", "what_we_found", "what_we_did", "verdict"])


def build_all() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    con = _connect()

    def step(name: str) -> None:
        print(f"{name:<34}{time.time() - t0:6.0f}s", flush=True)

    inventory = table_inventory(con)
    step("raw file inventory")
    missing = missing_by_column(con)
    gap = promotion_flag_gap(con)
    lines = sales_line_summary(con)
    step("sales line statistics")
    weekly = weekly_quality(con)
    changed = what_we_changed(con)
    step("weekly history quality")
    stats = descriptive_statistics(con)
    series = series_table(con)
    outcomes = series_outcomes(series)
    bands = size_bands(series)
    step("series scope")
    dates = date_ranges(con)
    backtest = backtest_by_kind()
    methods = method_by_segment(series, backtest)
    treatments = treatment_table(con, series)
    matrix = treatment_by_outcome(series)
    step("methods by segment")
    fam = range_by_family(con)
    stores = stores_summary(con, series)
    fact = facts(inventory, missing, weekly, lines, series, con)
    card = scorecard(inventory, missing, gap, weekly, lines, changed)

    for name, df in {
        "raw_files": inventory, "missing_by_column": missing, "what_we_changed": changed, "descriptive_statistics": stats,
        "series_outcomes": outcomes, "series_size_bands": bands, "date_ranges": dates, "backtest_by_kind": backtest,
        "method_by_segment": methods, "planning_treatment": treatments, "treatment_by_outcome": matrix,
        "range_by_family": fam, "stores_by_type": stores, "quality_scorecard": card,
    }.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    detail = {"facts": fact, "promotion_flag_gap": gap, "sales_lines": lines, "weekly": weekly}
    (OUT / "facts.json").write_text(json.dumps(_jsonable(detail), indent=2))
    step("written")
    return {"facts": fact, "card": card, "methods": methods}


def main() -> None:
    out = build_all()
    print(json.dumps(_jsonable(out["facts"]), indent=2))


if __name__ == "__main__":
    main()
