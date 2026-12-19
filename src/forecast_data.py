"""Phase 3 data layer: the weekly history as a matrix, and the calendar that is known in advance.

Forecasting methods want a rectangle. One row per store and item series, one column
per week. Blank weeks (a dark store, items missing from the data) stay blank here.
A separate gap filled copy exists for methods that cannot read a blank, and accuracy
is only ever scored on weeks that were really observed.

The calendar part holds only things a planner knows weeks ahead: paydays, holidays,
Christmas and the closure days. Nothing in it comes from sales.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from src import config

CLEAN_FROM = pd.Timestamp("2015-06-08")        # the sales data is complete from this week
LAST_WEEK = pd.Timestamp(config.LAST_COMPLETE_WEEK)
FUTURE_WEEKS = 12                               # calendar is built this far past the last week of history
QUAKE = (pd.Timestamp("2016-04-11"), pd.Timestamp("2016-05-16"))
GAP_FILL_LIMIT = 8                              # longest run of blank weeks that is bridged for training


@dataclass
class Panel:
    """Everything the forecasting code reads."""
    series: pd.DataFrame          # one row per series: store_nbr, item_nbr, family, perishable and friends
    weeks: pd.DatetimeIndex       # history weeks, Monday starts
    y: np.ndarray                 # units, series by week, blank weeks are NaN
    y_filled: np.ndarray          # the same with short blanks bridged, for methods that cannot read NaN
    promo_days: np.ndarray        # promoted days in the week, series by week, NaN where unknown
    calendar: pd.DataFrame        # one row per week, history and future
    store_week_holidays: pd.DataFrame   # local and regional holiday days, store by week


def _week_index(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq="7D")


def load_series_table(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """One row per series with the descriptors used as model inputs and for reporting."""
    processed = config.PROCESSED.as_posix()
    interim = config.INTERIM.as_posix()
    df = con.execute(f"""
        SELECT s.store_nbr, s.item_nbr, s.family, s.perishable, s.lifecycle, s.units_52, s.xyz, s.pattern,
               s.item_abc, s.method_group, st.city, st.state, st.type AS store_type, st.cluster, it.class AS item_class
        FROM read_parquet('{processed}/segments_series.parquet') s
        JOIN read_parquet('{interim}/stores.parquet') st USING (store_nbr)
        JOIN read_parquet('{interim}/items.parquet') it USING (item_nbr)
        ORDER BY s.store_nbr, s.item_nbr
    """).df()
    df["family_code"] = df.family.astype("category").cat.codes.astype("int16")
    df["store_type_code"] = df.store_type.astype("category").cat.codes.astype("int8")
    df["perishable"] = df.perishable.astype(bool)
    return df


def load_matrices(con: duckdb.DuckDBPyConnection, series: pd.DataFrame, weeks: pd.DatetimeIndex):
    """Pivot the weekly table into series by week arrays."""
    processed = config.PROCESSED.as_posix()
    arr = con.execute(f"""
        SELECT store_nbr, item_nbr, week_start, units, promo_days, promo_tracked
        FROM read_parquet('{processed}/weekly_demand.parquet')
        WHERE week_start >= DATE '{weeks[0]:%Y-%m-%d}'
    """).fetchnumpy()
    key = pd.MultiIndex.from_frame(series[["store_nbr", "item_nbr"]])
    row = key.get_indexer(pd.MultiIndex.from_arrays([arr["store_nbr"], arr["item_nbr"]]))
    col = ((pd.to_datetime(arr["week_start"]) - weeks[0]).days // 7).to_numpy()
    keep = (row >= 0) & (col >= 0) & (col < len(weeks))
    y = np.full((len(series), len(weeks)), np.nan, dtype=np.float32)
    promo = np.full_like(y, np.nan)
    units = np.ma.filled(arr["units"].astype("float64"), np.nan)
    pdays = np.ma.filled(arr["promo_days"].astype("float64"), np.nan)
    y[row[keep], col[keep]] = units[keep]
    promo[row[keep], col[keep]] = pdays[keep]
    return y, promo


def fill_short_gaps(y: np.ndarray, limit: int = GAP_FILL_LIMIT) -> np.ndarray:
    """Bridge blank weeks inside a series' life by linear interpolation.

    Used only as model input. Leading and trailing blanks stay blank, because a
    series that has not started or has stopped is a different thing from a gap.
    """
    frame = pd.DataFrame(y.T)
    filled = frame.interpolate(limit=limit, limit_area="inside")
    return filled.to_numpy().T.astype(np.float32)


def build_calendar(first_week: pd.Timestamp, last_week: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weekly calendar features and local holiday days by store.

    Every column is known long before the week arrives, so it is safe to use when
    forecasting.
    """
    days = pd.date_range(first_week, last_week + pd.Timedelta(days=6), freq="D")
    cal = pd.DataFrame({"date": days})
    cal["week_start"] = cal.date - pd.to_timedelta(cal.date.dt.dayofweek, unit="D")
    cal["dom"] = cal.date.dt.day
    cal["dim"] = cal.date.dt.days_in_month
    cal["first5"] = (cal.dom <= 5).astype(int)                 # the first days of the month, after the pay cycle
    cal["last2"] = (cal.dom >= cal.dim - 1).astype(int)
    cal["closure"] = (((cal.date.dt.month == 12) & (cal.dom == 25)) | ((cal.date.dt.month == 1) & (cal.dom == 1))).astype(int)

    holidays = pd.read_parquet(config.INTERIM / "holidays_events.parquet")
    holidays["date"] = pd.to_datetime(holidays["date"])
    is_holiday = holidays.type.isin(["Holiday", "Transfer", "Additional", "Bridge"]) & ~holidays.transferred.astype(bool)
    national = holidays[is_holiday & (holidays.locale == "National")]
    events = holidays[(holidays.type == "Event") & (holidays.locale == "National")
                      & ~holidays.description.str.contains("Terremoto", case=False)]
    cal["national_holiday"] = cal.date.isin(national.date).astype(int)
    cal["event"] = cal.date.isin(events.date).astype(int)

    weekly = cal.groupby("week_start").agg(
        first5_days=("first5", "sum"), last2_days=("last2", "sum"), closure_days=("closure", "sum"),
        national_holiday_days=("national_holiday", "sum"), event_days=("event", "sum"),
    ).reset_index()
    weekly["holds_first"] = (weekly.week_start + pd.Timedelta(days=6)).dt.day <= 7
    thursday = weekly.week_start + pd.Timedelta(days=3)
    weekly["month"] = thursday.dt.month
    weekly["week_of_year"] = thursday.dt.isocalendar().week.astype(int)
    dec25 = pd.to_datetime(weekly.week_start.dt.year.astype(str) + "-12-25")
    weekly["christmas_week"] = ((dec25 >= weekly.week_start) & (dec25 < weekly.week_start + pd.Timedelta(days=7))).astype(int)
    weekly["weeks_to_christmas"] = ((dec25 - weekly.week_start).dt.days // 7).clip(-4, 52)
    weekly = weekly.set_index("week_start")

    # Local and regional holidays depend on where the store is.
    stores = pd.read_parquet(config.INTERIM / "stores.parquet")
    local = holidays[is_holiday & holidays.locale.isin(["Local", "Regional"])].copy()
    local["week_start"] = local.date - pd.to_timedelta(local.date.dt.dayofweek, unit="D")
    rows = []
    for st in stores.itertuples():
        mine = local[((local.locale == "Local") & (local.locale_name == st.city))
                     | ((local.locale == "Regional") & (local.locale_name == st.state))]
        counts = mine.groupby("week_start").size()
        rows.append(counts.reindex(weekly.index, fill_value=0).rename(st.store_nbr))
    local_by_store = pd.concat(rows, axis=1).T
    return weekly, local_by_store


def load_panel(con: duckdb.DuckDBPyConnection | None = None) -> Panel:
    con = con or duckdb.connect()
    series = load_series_table(con)
    weeks = _week_index(CLEAN_FROM, LAST_WEEK)
    y, promo = load_matrices(con, series, weeks)
    calendar, local = build_calendar(CLEAN_FROM, LAST_WEEK + pd.Timedelta(weeks=FUTURE_WEEKS))
    return Panel(series=series, weeks=weeks, y=y, y_filled=fill_short_gaps(y), promo_days=promo,
                 calendar=calendar, store_week_holidays=local)


def origin_index(panel: Panel, origin: str | pd.Timestamp) -> int:
    return int(panel.weeks.get_loc(pd.Timestamp(origin)))
