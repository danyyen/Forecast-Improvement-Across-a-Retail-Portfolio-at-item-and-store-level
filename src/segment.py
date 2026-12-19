"""Phase 2: segment the range so each part gets the right method and the right attention.

Two views, because two different people use them.

* The item view is for the demand planner. A planner owns an item across the whole
  account, so importance (ABC), variability (XYZ), seasonality, promotion exposure
  and lifecycle are measured per item and turned into a planning treatment.
* The series view is for the forecasting engine. A series is one item in one store.
  Its demand pattern (steady, variable, occasional, lumpy) decides which family of
  statistical methods is worth testing in Phase 3.

Every threshold below is a convention that planners know, and each is stated here
with the reason it was kept or changed.

Run from the project root:
    python -m src.segment
"""
from __future__ import annotations

import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src import config

# ---------------------------------------------------------------------------
# Windows. Everything is measured on the last 52 complete weeks, the most recent
# year of clean data. History depth is judged on the last 104 weeks.
# ---------------------------------------------------------------------------
LAST_WEEK = pd.Timestamp(config.LAST_COMPLETE_WEEK)
LAST52_START = LAST_WEEK - pd.Timedelta(weeks=51)
LAST104_START = LAST_WEEK - pd.Timedelta(weeks=103)
LAST52_END_DAY = LAST_WEEK + pd.Timedelta(days=6)

# Seasonality is read from two full yearly cycles (June 2015 to May 2017). The weeks
# after the April 2016 earthquake are left out so one shock cannot pose as a season.
SEASON_START, SEASON_END = pd.Timestamp("2015-06-08"), pd.Timestamp("2017-06-05")
SEASON_SPLIT = pd.Timestamp("2016-06-06")
QUAKE_START, QUAKE_END = pd.Timestamp("2016-04-11"), pd.Timestamp("2016-05-16")

# A series or item with fewer weeks than this on the range has no usable history yet.
COLD_START_WEEKS = 26

# ABC on units: A is the items that make up the first 80% of volume, B the next 15%.
ABC_A_SHARE, ABC_B_SHARE = 0.80, 0.95

# XYZ on the coefficient of variation of weekly units. The usual 0.5 and 1.0 cut offs
# are kept, so the classes mean the same thing to any planner who reads them.
XYZ_X_MAX, XYZ_Y_MAX = 0.5, 1.0

# Demand pattern (Syntetos and Boylan): a series sells in fewer than 1 week in 1.32
# once it is "occasional", and its sale sizes are "swingy" above a squared CV of 0.49.
SBC_ADI, SBC_CV2 = 1.32, 0.49

# Promotion exposure is the share of selling days flagged as on promotion.
PROMO_LIGHT_MAX, PROMO_HEAVY_MIN = 0.10, 0.30
SUSTAINED_RUN_DAYS = 7          # a promotion run this long counts as sustained, not a short deal

# Seasonality counts only when the monthly shape repeats in both years and is big
# enough to matter. A weekly decomposition (STL) was tried and rejected: with two
# cycles it fits almost any pattern and called 99% of items seasonal.
SEASON_STRONG = {"repeatability": 0.70, "amplitude": 0.15}
SEASON_SOME = {"repeatability": 0.50, "amplitude": 0.08}
SEASON_MIN_WEEKS_MISSING = 6    # an item needs nearly every week in the window


# ---------------------------------------------------------------------------
# Classification rules. Each one is a small pure function so it can be tested.
# ---------------------------------------------------------------------------
def classify_xyz(cv: pd.Series) -> pd.Series:
    out = pd.Series(np.where(cv <= XYZ_X_MAX, "X", np.where(cv <= XYZ_Y_MAX, "Y", "Z")), index=cv.index)
    return out.where(cv.notna())


def classify_pattern(adi: pd.Series, cv2: pd.Series) -> pd.Series:
    """Steady, variable, occasional or lumpy, from how often and how evenly an item sells."""
    frequent = adi < SBC_ADI
    even = cv2 < SBC_CV2
    out = np.select(
        [frequent & even, frequent & ~even, ~frequent & even],
        ["steady", "variable", "occasional"],
        default="lumpy",
    )
    return pd.Series(out, index=adi.index).where(adi.notna() & cv2.notna())


def classify_abc(run_rate: pd.Series) -> pd.Series:
    """A for the items that carry the first 80% of units, B the next 15%, C the rest.

    The item that crosses a threshold belongs to the higher class, so the A class
    always reaches the 80% mark.
    """
    ordered = run_rate.dropna().sort_values(ascending=False)
    share_before = ordered.cumsum().shift(fill_value=0.0) / ordered.sum()
    labels = np.where(share_before < ABC_A_SHARE, "A", np.where(share_before < ABC_B_SHARE, "B", "C"))
    return pd.Series(labels, index=ordered.index).reindex(run_rate.index)


def classify_promo(share_days: pd.Series) -> pd.Series:
    out = np.select(
        [share_days <= 0, share_days < PROMO_LIGHT_MAX, share_days < PROMO_HEAVY_MIN],
        ["none", "light", "moderate"],
        default="heavy",
    )
    return pd.Series(out, index=share_days.index).where(share_days.notna())


def classify_history(usable_weeks_104: pd.Series) -> pd.Series:
    out = np.select(
        [usable_weeks_104 >= 90, usable_weeks_104 >= 52, usable_weeks_104 >= COLD_START_WEEKS],
        ["two years", "one to two years", "six to twelve months"],
        default="under six months",
    )
    return pd.Series(out, index=usable_weeks_104.index)


def seasonality_profile(weekly: pd.DataFrame, min_weeks: int) -> pd.DataFrame:
    """Does an item's monthly shape repeat from one year to the next, and is it big?

    `weekly` has item_nbr, week_start and value (demand per store). Returns one row
    per item with the size of the monthly swing (amplitude), how closely the two
    yearly shapes agree (repeatability), the peak month and a class.
    """
    weekly = weekly.copy()
    weekly["week_start"] = pd.to_datetime(weekly["week_start"])
    counts = weekly.groupby("item_nbr").size()
    weekly = weekly[weekly.item_nbr.isin(counts[counts >= min_weeks].index)]
    if weekly.empty:
        return pd.DataFrame(columns=["amplitude", "repeatability", "peak_month", "seasonal_class"])
    weekly["cycle"] = np.where(weekly.week_start < SEASON_SPLIT, 1, 2)
    weekly["month"] = (weekly.week_start + pd.Timedelta(days=3)).dt.month

    monthly = weekly.groupby(["item_nbr", "cycle", "month"]).value.mean().unstack("month")
    shape = monthly.div(monthly.mean(axis=1), axis=0)
    first, second = shape.xs(1, level="cycle"), shape.xs(2, level="cycle")
    items = first.index.intersection(second.index)
    first, second = first.loc[items], second.loc[items]
    both = (first + second) / 2

    # A shape that is flat in one of the years has no correlation to measure. It did not repeat.
    with np.errstate(invalid="ignore", divide="ignore"):
        repeat = pd.Series(
            [first.loc[i].corr(second.loc[i], min_periods=8) for i in items], index=items, name="repeatability"
        ).fillna(0.0)
    out = pd.DataFrame({"amplitude": both.std(axis=1), "repeatability": repeat,
                        "peak_month": both.fillna(-1).idxmax(axis=1)})
    strong = (out.repeatability >= SEASON_STRONG["repeatability"]) & (out.amplitude >= SEASON_STRONG["amplitude"])
    some = (out.repeatability >= SEASON_SOME["repeatability"]) & (out.amplitude >= SEASON_SOME["amplitude"])
    out["seasonal_class"] = np.where(strong, "strong", np.where(some, "some", "none"))
    out.loc[out.seasonal_class == "none", "peak_month"] = np.nan    # a peak only means something for a seasonal item
    return out


def assign_treatment(items: pd.DataFrame) -> pd.Series:
    """The planning treatment for each item, first matching rule wins.

    Needs columns: has_active_stores, weeks_on_range, abc, xyz, promo_class, seasonal_class.
    """
    t = pd.Series("Fully automated", index=items.index)
    ab = items.abc.isin(["A", "B"])
    planner_owned = (items.abc == "A") & (
        (items.xyz != "X") | (items.promo_class == "heavy") | (items.seasonal_class == "strong")
    )
    t[ab] = "Automated, exceptions reviewed"
    t[planner_owned] = "Planner owned"
    t[items.weeks_on_range < COLD_START_WEEKS] = "New item watch"
    t[~items.has_active_stores] = "Retire review"
    return t


# Starting methods to test in Phase 3. The backtest decides, not this table.
CANDIDATE_METHODS = {
    "steady": "Seasonal naive and exponential smoothing, with calendar and promotion inputs",
    "variable": "Machine learning with calendar and promotion inputs, against exponential smoothing",
    "occasional": "Intermittent demand methods (Croston, SBA, TSB) and min max rules",
    "lumpy": "Intermittent demand methods (Croston, SBA, TSB) and min max rules",
    "new": "Borrow the shape of similar items until 26 weeks of history exist",
    "dormant": "No forecast. Review for delisting",
    "limited data": "Simple average until more history exists",
}


# ---------------------------------------------------------------------------
# Building the tables
# ---------------------------------------------------------------------------
def _d(ts: pd.Timestamp) -> str:
    return ts.strftime("%Y-%m-%d")


def build(processed: Path, interim: Path, out_dir: Path, con: duckdb.DuckDBPyConnection | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    con = con or duckdb.connect()
    con.execute("PRAGMA enable_progress_bar = false")
    weekly = f"read_parquet('{(processed / 'weekly_demand.parquet').as_posix()}')"
    pairs = f"read_parquet('{(processed / 'pair_summary.parquet').as_posix()}')"
    items_src = f"read_parquet('{(interim / 'items.parquet').as_posix()}')"
    train = f"read_parquet('{(interim / 'train.parquet').as_posix()}')"
    a52, b52, a104 = _d(LAST52_START), _d(LAST_WEEK), _d(LAST104_START)

    # Series level statistics on the last 52 weeks.
    con.execute(f"""
        CREATE OR REPLACE TABLE series_stats AS
        SELECT store_nbr, item_nbr,
               COUNT(units) FILTER (WHERE week_start >= DATE '{a52}') AS usable_52,
               COUNT(*) FILTER (WHERE units > 0 AND week_start >= DATE '{a52}') AS selling_52,
               SUM(units) FILTER (WHERE week_start >= DATE '{a52}') AS units_52,
               AVG(units) FILTER (WHERE week_start >= DATE '{a52}') AS mean_52,
               STDDEV_SAMP(units) FILTER (WHERE week_start >= DATE '{a52}') AS sd_52,
               AVG(units) FILTER (WHERE units > 0 AND week_start >= DATE '{a52}') AS mean_nonzero,
               STDDEV_SAMP(units) FILTER (WHERE units > 0 AND week_start >= DATE '{a52}') AS sd_nonzero,
               COUNT(units) AS usable_104
        FROM {weekly}
        WHERE week_start BETWEEN DATE '{a104}' AND DATE '{b52}'
        GROUP BY ALL
    """)

    # Promotion style from the daily flags: how much of the year is on promotion, and
    # whether it comes as sustained runs or short deals.
    con.execute(f"""
        CREATE OR REPLACE TABLE series_promo AS
        WITH t AS (
            SELECT store_nbr, item_nbr, date, onpromotion,
                   row_number() OVER (PARTITION BY store_nbr, item_nbr ORDER BY date) AS rn
            FROM {train}
            WHERE date BETWEEN DATE '{a52}' AND DATE '{_d(LAST52_END_DAY)}'
        ),
        totals AS (SELECT store_nbr, item_nbr, COUNT(*) AS selling_days FROM t GROUP BY ALL),
        p AS (
            SELECT store_nbr, item_nbr,
                   rn - row_number() OVER (PARTITION BY store_nbr, item_nbr ORDER BY date) AS run_id
            FROM t WHERE onpromotion
        ),
        runs AS (SELECT store_nbr, item_nbr, run_id, COUNT(*) AS run_days FROM p GROUP BY ALL),
        agg AS (
            SELECT store_nbr, item_nbr, SUM(run_days) AS promo_days,
                   SUM(CASE WHEN run_days >= {SUSTAINED_RUN_DAYS} THEN run_days ELSE 0 END) AS sustained_days
            FROM runs GROUP BY ALL
        )
        SELECT t.store_nbr, t.item_nbr, t.selling_days,
               COALESCE(a.promo_days, 0) AS promo_days, COALESCE(a.sustained_days, 0) AS sustained_days
        FROM totals t LEFT JOIN agg a USING (store_nbr, item_nbr)
    """)

    series = con.execute(f"""
        SELECT p.store_nbr, p.item_nbr, i.family, i.perishable, p.is_active, p.first_week,
               s.usable_52, s.selling_52, s.units_52, s.mean_52, s.sd_52, s.mean_nonzero, s.sd_nonzero,
               COALESCE(s.usable_104, 0) AS usable_104,
               pr.selling_days, pr.promo_days, pr.sustained_days
        FROM {pairs} p
        JOIN {items_src} i USING (item_nbr)
        LEFT JOIN series_stats s USING (store_nbr, item_nbr)
        LEFT JOIN series_promo pr USING (store_nbr, item_nbr)
    """).df()
    series["first_week"] = pd.to_datetime(series["first_week"])
    numeric = ["usable_52", "selling_52", "units_52", "mean_52", "sd_52", "mean_nonzero", "sd_nonzero",
               "usable_104", "selling_days", "promo_days", "sustained_days"]
    series[numeric] = series[numeric].apply(pd.to_numeric, errors="coerce").astype(float)

    # Item level: weekly demand per store across the active series, last 52 weeks.
    item_weekly = con.execute(f"""
        SELECT d.item_nbr, d.week_start, AVG(d.units) AS per_store, SUM(d.units) AS units,
               SUM(d.promo_days) AS promo_days, SUM(d.sale_days) AS sale_days
        FROM {weekly} d JOIN {pairs} p USING (store_nbr, item_nbr)
        WHERE p.is_active AND d.units IS NOT NULL AND d.week_start BETWEEN DATE '{a52}' AND DATE '{b52}'
        GROUP BY ALL
    """).df()
    item_stats = item_weekly.groupby("item_nbr").agg(
        weeks_sold=("week_start", "size"), mean_per_store=("per_store", "mean"), sd_per_store=("per_store", "std"),
        units_52=("units", "sum"), promo_days=("promo_days", "sum"), sale_days=("sale_days", "sum"),
    )
    item_stats["cv"] = item_stats.sd_per_store / item_stats.mean_per_store
    item_stats["run_rate_year"] = item_stats.units_52 / item_stats.weeks_sold * 52
    item_stats["promo_share_days"] = item_stats.promo_days / item_stats.sale_days

    # One row per item, including items with no active store so they can be retired explicitly.
    meta = con.execute(f"SELECT item_nbr, family, perishable FROM {items_src}").df().set_index("item_nbr")
    on_range = series.groupby("item_nbr").agg(active_stores=("is_active", "sum"), chain_first_week=("first_week", "min"))
    item = meta.join(on_range, how="inner").join(item_stats, how="left")
    item["has_active_stores"] = item.active_stores > 0
    item["weeks_on_range"] = (LAST_WEEK - item.chain_first_week).dt.days // 7 + 1
    item["abc"] = classify_abc(item.run_rate_year)
    item["xyz"] = classify_xyz(item.cv)
    item["promo_class"] = classify_promo(item.promo_share_days)

    # Seasonality from two full cycles.
    season_weekly = con.execute(f"""
        SELECT d.item_nbr, d.week_start, AVG(d.units) AS value
        FROM {weekly} d JOIN {pairs} p USING (store_nbr, item_nbr)
        WHERE p.is_active AND d.units IS NOT NULL
          AND d.week_start BETWEEN DATE '{_d(SEASON_START)}' AND DATE '{_d(SEASON_END)}'
          AND d.week_start NOT BETWEEN DATE '{_d(QUAKE_START)}' AND DATE '{_d(QUAKE_END)}'
        GROUP BY ALL
    """).df()
    n_season_weeks = len(pd.date_range(SEASON_START, SEASON_END, freq="7D")) - len(
        pd.date_range(QUAKE_START, QUAKE_END, freq="7D"))
    seasonal = seasonality_profile(season_weekly, min_weeks=n_season_weeks - SEASON_MIN_WEEKS_MISSING)
    item = item.join(seasonal)
    item["seasonal_class"] = item.seasonal_class.fillna("unknown")
    item["treatment"] = assign_treatment(item)

    # Series level classes.
    s = series
    s["cv"] = s.sd_52 / s.mean_52
    s["adi"] = s.usable_52 / s.selling_52.replace(0, np.nan)
    s["cv2_nonzero"] = (s.sd_nonzero / s.mean_nonzero) ** 2
    judged = (s.usable_52 >= COLD_START_WEEKS) & (s.selling_52 > 0)
    s["xyz"] = classify_xyz(s.cv.where(judged))
    s["pattern"] = classify_pattern(s.adi.where(judged), s.cv2_nonzero.where(judged))
    s["promo_share_days"] = s.promo_days / s.selling_days
    s["promo_class"] = classify_promo(s.promo_share_days)
    sustained = s.sustained_days / s.promo_days.replace(0, np.nan)
    s["promo_style"] = np.where(s.promo_days <= 0, "none", np.where(sustained >= 0.5, "sustained", "short deals"))
    s["history"] = classify_history(s.usable_104)
    weeks_since_launch = (LAST_WEEK - s.first_week).dt.days // 7 + 1
    s["lifecycle"] = np.where(~s.is_active, "dormant", np.where(weeks_since_launch < COLD_START_WEEKS, "new", "established"))
    s = s.merge(item[["abc", "seasonal_class", "treatment"]].rename(
        columns={"abc": "item_abc", "seasonal_class": "item_seasonality", "treatment": "item_treatment"}),
        left_on="item_nbr", right_index=True, how="left")

    method_key = np.where(s.lifecycle == "dormant", "dormant",
                  np.where(s.lifecycle == "new", "new",
                  np.where(s.pattern.isna(), "limited data", s.pattern.fillna(""))))
    s["candidate_methods"] = pd.Series(method_key, index=s.index).map(CANDIDATE_METHODS)
    s["method_group"] = method_key

    keep = ["store_nbr", "item_nbr", "family", "perishable", "lifecycle", "history", "units_52", "mean_52", "cv", "adi",
            "cv2_nonzero", "xyz", "pattern", "promo_share_days", "promo_class", "promo_style", "item_abc",
            "item_seasonality", "item_treatment", "method_group", "candidate_methods"]
    s_out = s[keep].copy()
    s_out["perishable"] = s_out.perishable.astype(bool)

    item_keep = ["family", "perishable", "has_active_stores", "active_stores", "weeks_on_range", "run_rate_year", "abc",
                 "cv", "xyz", "promo_share_days", "promo_class", "amplitude", "repeatability", "peak_month",
                 "seasonal_class", "treatment"]
    item_out = item[item_keep].reset_index()
    item_out["perishable"] = item_out.perishable.astype(bool)

    s_out.to_parquet(out_dir / "segments_series.parquet", index=False)
    item_out.to_parquet(out_dir / "segments_item.parquet", index=False)
    return {"series": len(s_out), "items": len(item_out)}


def summaries(item: pd.DataFrame, series: pd.DataFrame) -> dict:
    """Plain summary tables: how many items or series, and how much volume, per segment."""
    live = item[item.abc.notna()]
    total = live.run_rate_year.sum()

    treatment = item.groupby("treatment").agg(items=("item_nbr", "size"), annual_units=("run_rate_year", "sum")).reset_index()
    treatment["pct_of_items"] = 100 * treatment["items"] / treatment["items"].sum()
    treatment["pct_of_units"] = 100 * treatment.annual_units.fillna(0) / total

    judged = series[series.lifecycle == "established"].dropna(subset=["pattern"])
    pattern = judged.groupby("pattern").agg(series=("item_nbr", "size"), units_52=("units_52", "sum")).reset_index()
    pattern["pct_of_series"] = 100 * pattern.series / pattern.series.sum()
    pattern["pct_of_units"] = 100 * pattern.units_52 / pattern.units_52.sum()

    matrix = live.groupby(["abc", "xyz"]).agg(items=("item_nbr", "size"), annual_units=("run_rate_year", "sum")).reset_index()
    matrix["pct_of_units"] = 100 * matrix.annual_units / total
    return {"treatment": treatment, "pattern": pattern, "abc_xyz": matrix}


def main() -> None:
    t0 = time.time()
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    tmp = config.INTERIM / "_duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"PRAGMA temp_directory = '{tmp.as_posix()}'")
    res = build(config.PROCESSED, config.INTERIM, config.PROCESSED, con=con)
    item = pd.read_parquet(config.PROCESSED / "segments_item.parquet")
    config.OUTPUTS.mkdir(parents=True, exist_ok=True)
    item.to_csv(config.OUTPUTS / "item_segments.csv", index=False)
    series = pd.read_parquet(config.PROCESSED / "segments_series.parquet")
    for name, table in summaries(item, series).items():
        table.round(2).to_csv(config.OUTPUTS / f"segment_summary_{name}.csv", index=False)
    print(f"{res['series']:,} series, {res['items']:,} items in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
