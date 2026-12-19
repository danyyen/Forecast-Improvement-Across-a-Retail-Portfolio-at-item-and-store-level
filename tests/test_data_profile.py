"""Checks for the data profile, run against tiny files where the right answer is known.

    python -m pytest tests -q
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd
import pytest

from src import data_profile as dp


def _write(con, df: pd.DataFrame, path) -> None:
    con.register("tmp_df", df)
    con.execute(f"COPY (SELECT * FROM tmp_df) TO '{path.as_posix()}' (FORMAT PARQUET)")
    con.unregister("tmp_df")


@pytest.fixture
def raw_folder(tmp_path):
    con = duckdb.connect()
    d = pd.to_datetime(["2016-01-04", "2016-01-04", "2016-01-05"]).date
    # one duplicated key (same date, store and item twice) and one blank promotion flag
    _write(con, pd.DataFrame({"id": [1, 2, 3], "date": d, "store_nbr": [1, 1, 2], "item_nbr": [10, 10, 11],
                              "unit_sales": [3.0, 4.0, 5.0], "onpromotion": [True, None, False]}), tmp_path / "train.parquet")
    _write(con, pd.DataFrame({"id": [4], "date": pd.to_datetime(["2016-01-06"]).date, "store_nbr": [1], "item_nbr": [10],
                              "onpromotion": [False]}), tmp_path / "test.parquet")
    _write(con, pd.DataFrame({"store_nbr": [1, 2], "city": ["A", "B"], "state": ["S", "S"], "type": ["A", "B"], "cluster": [1, 2]}),
           tmp_path / "stores.parquet")
    _write(con, pd.DataFrame({"item_nbr": [10, 11], "family": ["X", "Y"], "class": [1, 2], "perishable": [False, True]}),
           tmp_path / "items.parquet")
    _write(con, pd.DataFrame({"date": pd.to_datetime(["2016-01-04", "2016-01-05"]).date, "store_nbr": [1, 1], "transactions": [100, 120]}),
           tmp_path / "transactions.parquet")
    _write(con, pd.DataFrame({"date": pd.to_datetime(["2016-01-04", "2016-01-05"]).date, "dcoilwtico": [30.0, np.nan]}),
           tmp_path / "oil.parquet")
    _write(con, pd.DataFrame({"date": pd.to_datetime(["2016-01-01"]).date, "type": ["Holiday"], "locale": ["National"],
                              "locale_name": ["E"], "description": ["New Year"], "transferred": [False]}),
           tmp_path / "holidays_events.parquet")
    return con, tmp_path


def test_inventory_counts_duplicates_on_the_unique_key(raw_folder):
    """Two sales lines for the same date, store and item are one duplicate, even if the units differ."""
    con, folder = raw_folder
    inv = dp.table_inventory(con, folder).set_index("file")
    assert inv.loc["train", "duplicate_rows"] == 1
    assert inv.loc["test", "duplicate_rows"] == 0
    assert inv.loc["train", "rows"] == 3


def test_inventory_counts_missing_cells(raw_folder):
    con, folder = raw_folder
    inv = dp.table_inventory(con, folder).set_index("file")
    assert inv.loc["train", "missing_cells"] == 1
    assert inv.loc["oil", "missing_cells"] == 1
    assert inv.loc["stores", "missing_cells"] == 0
    assert inv.loc["train", "first_date"] == pd.Timestamp("2016-01-04").date()


def test_missing_by_column_only_flags_the_blank_columns(raw_folder):
    con, folder = raw_folder
    m = dp.missing_by_column(con, folder)
    bad = m[m.missing > 0]
    assert set(zip(bad.file, bad.column)) == {("train", "onpromotion"), ("oil", "dcoilwtico")}
    assert bad.set_index("column").loc["onpromotion", "share_missing"] == pytest.approx(1 / 3)


def test_what_we_changed_adds_up_and_does_not_double_count(tmp_path):
    """Each week falls in one treatment. Raw units are the denominator."""
    con = duckdb.connect()
    rows = [  # store_week_status, item_feed_gap, is_outlier, units_raw, units, units_returned
        ("ok", False, False, 100.0, 100.0, 0.0),          # normal
        ("ok", True, False, 50.0, None, 0.0),             # item missing from the data
        ("closed_or_missing", False, False, 20.0, None, 0.0),   # store dark
        ("ok", False, True, 1000.0, 100.0, 0.0),          # spike capped, 900 removed
        ("ok", False, False, 30.0, 30.0, -5.0),           # a return
    ]
    df = pd.DataFrame(rows, columns=["store_week_status", "item_feed_gap", "is_outlier", "units_raw", "units", "units_returned"])
    _write(con, df, tmp_path / "weekly_demand.parquet")
    out = dp.what_we_changed(con, tmp_path).set_index("treatment")
    total = 100 + 50 + 20 + 1000 + 30
    assert out.loc["Items missing from the data, blanked", "units"] == 50
    assert out.loc["Store dark or opening week, blanked", "units"] == 20
    assert out.loc["One off spikes, capped", "units"] == 900
    assert out.loc["Returns, kept apart from demand", "units"] == 5
    assert out.loc["One off spikes, capped", "pct_of_units"] == pytest.approx(100 * 900 / total)


def test_every_series_lands_in_exactly_one_outcome():
    life = pd.Series(["established", "established", "established", "new", "new", "dormant"])
    conf = pd.Series(["full", None, "low", "low", None, None])
    got = dp.outcome_of(life, conf).tolist()
    assert got == ["full", "gaps", "flat", "flat", "tiny", "stopped"]


def test_outcome_table_covers_the_whole_range_of_series():
    series = pd.DataFrame({
        "item_nbr": range(6), "lifecycle": ["established"] * 3 + ["new", "new", "dormant"],
        "confidence": ["full", None, "low", "low", None, None], "units_52": [100.0, 10.0, 5.0, 2.0, 1.0, 7.0]})
    series["outcome"] = dp.outcome_of(series.lifecycle, series.confidence)
    table = dp.series_outcomes(series)
    assert table.series.sum() == 6
    assert table.pct_of_series.sum() == pytest.approx(100)
    assert table.pct_of_units.sum() == pytest.approx(100)
    assert list(table.outcome) == list(dp.OUTCOME_LABEL)


def test_size_bands_put_each_series_in_one_band_and_share_sums_to_100():
    series = pd.DataFrame({"item_nbr": range(5), "lifecycle": ["established"] * 4 + ["new"],
                           "mean_52": [0.5, 3.0, 50.0, 400.0, 9.0], "units_52": [26.0, 156.0, 2600.0, 20800.0, 99.0]})
    g = dp.size_bands(series).set_index("band")
    assert g.series.sum() == 4                      # the new series is left out
    assert g.loc["Under 1", "series"] == 1 and g.loc["100 or more", "series"] == 1
    assert g.pct_of_units.sum() == pytest.approx(100)
    assert g.loc["100 or more", "pct_of_units"] > 80


def test_treatment_by_outcome_counts_every_series_once():
    series = pd.DataFrame({
        "item_treatment": ["Planner owned", "Planner owned", "Fully automated", "Retire review"],
        "outcome": ["full", "gaps", "full", "stopped"],
        "forecast_kind": ["steady", None, "lumpy", None]})
    m = dp.treatment_by_outcome(series).set_index("treatment")
    assert int(m.to_numpy().sum()) == 4
    assert m.loc["Planner owned", "steady"] == 1 and m.loc["Planner owned", "gaps"] == 1
    assert m.loc["Fully automated", "lumpy"] == 1
