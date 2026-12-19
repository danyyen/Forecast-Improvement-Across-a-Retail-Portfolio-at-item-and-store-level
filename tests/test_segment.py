"""Checks for the segmentation rules. Each test says what a planner would expect.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import config, segment


def test_xyz_uses_the_conventional_cut_offs():
    cv = pd.Series([0.1, 0.5, 0.51, 1.0, 1.01, np.nan])
    out = segment.classify_xyz(cv)
    assert out.tolist()[:5] == ["X", "X", "Y", "Y", "Z"]
    assert pd.isna(out.iloc[5])


def test_demand_pattern_follows_how_often_and_how_evenly_an_item_sells():
    adi = pd.Series([1.0, 1.0, 2.0, 2.0, 1.32, 1.31])
    cv2 = pd.Series([0.10, 0.60, 0.10, 0.60, 0.10, 0.49])
    out = segment.classify_pattern(adi, cv2)
    # frequent and even, frequent and swingy, occasional and even, occasional and swingy,
    # exactly 1.32 is occasional, exactly 0.49 is swingy
    assert out.tolist() == ["steady", "variable", "occasional", "lumpy", "occasional", "variable"]


def test_abc_classes_reach_80_and_95_percent_of_units():
    rates = pd.Series([50, 30, 10, 5, 5], index=[1, 2, 3, 4, 5], dtype=float)
    out = segment.classify_abc(rates)
    assert out.to_dict() == {1: "A", 2: "A", 3: "B", 4: "B", 5: "C"}
    shares = rates.groupby(out).sum() / rates.sum()
    assert shares["A"] == pytest.approx(0.80)
    assert shares["B"] == pytest.approx(0.15)


def test_the_item_that_crosses_the_80_percent_line_is_an_a_item():
    rates = pd.Series([60, 30, 5, 5], index=list("wxyz"), dtype=float)
    out = segment.classify_abc(rates)
    assert out["x"] == "A"     # 60 + 30 = 90 crosses 80, so x is still A


def test_abc_ignores_items_with_no_measured_demand():
    rates = pd.Series([10.0, np.nan, 5.0], index=[1, 2, 3])
    out = segment.classify_abc(rates)
    assert pd.isna(out[2])
    assert out[1] == "A"


def test_promotion_exposure_classes():
    share = pd.Series([0.0, 0.05, 0.10, 0.29, 0.30, 0.8])
    assert segment.classify_promo(share).tolist() == ["none", "light", "moderate", "moderate", "heavy", "heavy"]


def test_history_tiers_by_usable_weeks():
    weeks = pd.Series([104, 90, 89, 52, 51, 26, 25, 0])
    assert segment.classify_history(weeks).tolist() == [
        "two years", "two years", "one to two years", "one to two years",
        "six to twelve months", "six to twelve months", "under six months", "under six months",
    ]


def _weekly(item: int, values_by_week) -> pd.DataFrame:
    weeks = pd.date_range(segment.SEASON_START, segment.SEASON_END, freq="7D")
    weeks = weeks[~weeks.to_series().between(segment.QUAKE_START, segment.QUAKE_END).values]
    return pd.DataFrame({"item_nbr": item, "week_start": weeks, "value": [values_by_week(w) for w in weeks]})


def test_a_december_peak_that_repeats_is_strongly_seasonal():
    frame = pd.concat([
        _weekly(1, lambda w: 100 * (2.5 if w.month == 12 else 1.0)),                       # repeats, big
        _weekly(2, lambda w: 100 + (w.dayofyear * 7919 % 13)),                              # flat with small noise
        _weekly(3, lambda w: 100 * (4.0 if (w.year == 2015 and w.month == 11) else 1.0)),   # one off in the first year only
    ])
    out = segment.seasonality_profile(frame, min_weeks=60)
    assert out.loc[1, "seasonal_class"] == "strong"
    assert out.loc[1, "peak_month"] == 12
    assert out.loc[2, "seasonal_class"] == "none"
    assert out.loc[3, "seasonal_class"] == "none"    # a spike that does not come back is not a season


def test_items_without_enough_weeks_are_not_judged():
    frame = _weekly(7, lambda w: 100.0).head(30)
    out = segment.seasonality_profile(frame, min_weeks=90)
    assert 7 not in out.index


def _items(**rows) -> pd.DataFrame:
    base = dict(has_active_stores=True, weeks_on_range=100, abc="B", xyz="X", promo_class="light", seasonal_class="none")
    return pd.DataFrame([{**base, **r} for r in rows["rows"]])


def test_planning_treatment_rules_in_order():
    items = _items(rows=[
        dict(abc="A", xyz="X"),                                   # 0 steady important item
        dict(abc="A", xyz="Y"),                                   # 1 important and variable
        dict(abc="A", xyz="X", promo_class="heavy"),              # 2 important and heavily promoted
        dict(abc="A", xyz="X", seasonal_class="strong"),          # 3 important and seasonal
        dict(abc="B", xyz="Z", promo_class="heavy"),              # 4 B items never become planner owned
        dict(abc="C", xyz="Z"),                                   # 5 tail item
        dict(abc="A", xyz="Z", weeks_on_range=10),                # 6 new beats importance
        dict(abc="A", xyz="Z", has_active_stores=False),          # 7 retire beats everything
    ])
    out = segment.assign_treatment(items).tolist()
    assert out == [
        "Automated, exceptions reviewed", "Planner owned", "Planner owned", "Planner owned",
        "Automated, exceptions reviewed", "Fully automated", "New item watch", "Retire review",
    ]


# The checks below run against the real outputs when they exist.
SERIES = config.PROCESSED / "segments_series.parquet"
ITEMS = config.PROCESSED / "segments_item.parquet"
needs_outputs = pytest.mark.skipif(not (SERIES.exists() and ITEMS.exists()), reason="run python -m src.segment first")


@needs_outputs
def test_every_item_has_exactly_one_treatment():
    item = pd.read_parquet(ITEMS)
    assert item.item_nbr.is_unique
    assert item.treatment.notna().all()


@needs_outputs
def test_abc_classes_carry_80_15_5_percent_of_volume():
    item = pd.read_parquet(ITEMS)
    live = item[item.abc.notna()]
    share = live.groupby("abc").run_rate_year.sum() / live.run_rate_year.sum()
    assert share["A"] == pytest.approx(0.80, abs=0.02)
    assert share["B"] == pytest.approx(0.15, abs=0.02)


@needs_outputs
def test_series_table_has_one_row_per_store_and_item_and_a_method_for_each():
    s = pd.read_parquet(SERIES)
    assert not s.duplicated(["store_nbr", "item_nbr"]).any()
    assert s.method_group.notna().all()
    assert (s[s.lifecycle == "dormant"].method_group == "dormant").all()
