"""Checks for the baseline and promotion split of the forecast.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import promo_split as ps

BANDS = ["Few days (under 30% of weeks)", "Some days (30 to 60%)", "Most days (60 to 85%)", "Daily sellers (85% or more)"]
REFERENCE = {(BANDS[3], "heavy"): 57.0, (BANDS[3], "light"): 15.0}


def test_promo_class_uses_the_light_and_heavy_cut_at_four_days():
    assert list(ps.promo_class(np.array([0, 1, 3, 4, 7]))) == ["none", "light", "light", "heavy", "heavy"]


def test_implied_lift_is_on_the_log_of_one_plus_units_scale():
    got = ps.implied_lift_pct(np.array([20.0, 9.0]), np.array([10.0, 9.0]))
    assert got == pytest.approx([100 * (21 / 11 - 1), 0.0])


def _frame(forecast, baseline, promo_class):
    n = len(forecast)
    return pd.DataFrame({"row": np.arange(n), "forecast": forecast, "baseline": baseline, "promo_class": promo_class})


def test_check_labels_inside_below_above_and_not_checked():
    # Heavy promotions on daily sellers should lift about 57%. The model implies 55%, 10% and 200%.
    forecast = np.array([155.0, 110.0, 300.0, 150.0, 150.0])
    baseline = np.array([100.0, 100.0, 100.0, 100.0, 100.0])
    cls = ["heavy", "heavy", "heavy", "none", "heavy"]
    band = np.array([BANDS[3]] * 5, dtype=object)
    in_sample = np.array([True, True, True, True, False])
    got = ps.check_against_regression(_frame(forecast, baseline, cls), band, in_sample, REFERENCE)
    assert list(got.lift_check) == ["inside", "below", "above", "not checked", "not checked"]


def test_slower_shelves_are_compared_but_never_flagged():
    band = np.array([BANDS[1], BANDS[3]], dtype=object)
    reference = {**REFERENCE, (BANDS[1], "heavy"): 140.0}
    got = ps.check_against_regression(_frame(np.array([160.0, 160.0]), np.array([100.0, 100.0]), ["heavy", "heavy"]),
                                      band, np.array([True, True]), reference)
    assert list(got.compared) == [True, True]
    assert list(got.lift_check) == ["not checked", "inside"]
    table = ps.check_table(got)
    assert table.loc[table.band == BANDS[1], "share_inside_pct"].isna().all()
    assert table.loc[table.band == BANDS[3], "share_inside_pct"].iloc[0] == 100.0


def test_check_list_holds_only_flagged_rows_and_puts_the_biggest_gap_first():
    split = pd.DataFrame({"store_nbr": [1, 2, 3], "item_nbr": [9, 9, 9], "week_start": pd.to_datetime(["2017-08-14"] * 3),
                          "promo_class": ["heavy"] * 3, "promo_days": [7] * 3,
                          "baseline": [100.0, 100.0, 100.0], "forecast": [160.0, 400.0, 120.0]})
    split["row"] = np.arange(3)
    band = np.array([BANDS[3]] * 3, dtype=object)
    got = ps.check_list(ps.check_against_regression(split, band, np.array([True] * 3), REFERENCE))
    assert list(got.store_nbr) == [2, 3]                  # store 1 is inside the range
    assert list(got.lift_check) == ["above", "below"]
    assert got.gap_units.iloc[0] > got.gap_units.abs().iloc[1]


def test_normal_level_averages_only_weeks_without_a_promoted_day_and_needs_six():
    class Fake:
        y = np.array([[10.0] * 20 + [30.0] * 6, [10.0] * 22 + [30.0] * 4])
        promo_days = np.array([[0.0] * 20 + [5.0] * 6, [0.0] * 5 + [3.0] * 21])
    got = ps.normal_level(Fake)
    assert got[0] == pytest.approx(10.0)                  # the six promoted weeks are left out
    assert np.isnan(got[1])                               # only 5 normal weeks, not enough


def test_the_normal_level_gives_a_third_lift_and_the_status_table_splits_running_promotions():
    split = _frame(np.array([150.0, 150.0]), np.array([120.0, 100.0]), ["heavy", "heavy"])
    band = np.array([BANDS[3]] * 2, dtype=object)
    got = ps.check_against_regression(split, band, np.array([True, True]), REFERENCE,
                                      level=np.array([100.0, 100.0]), running=np.array([True, False]))
    assert got.lift_vs_normal_pct.tolist() == pytest.approx([100 * (151 / 101 - 1)] * 2)
    table = ps.status_table(got)
    assert set(table.status) == {"already on promotion", "new to promotion"}
    assert table.set_index("status").loc["already on promotion", "model_median_lift_pct"] < \
        table.set_index("status").loc["new to promotion", "model_median_lift_pct"]


def test_promotion_effect_and_baseline_add_to_the_forecast():
    split = _frame(np.array([120.0, 80.0]), np.array([100.0, 80.0]), ["light", "none"])
    split["promotion_effect"] = split.forecast - split.baseline
    assert (split.baseline + split.promotion_effect).tolist() == split.forecast.tolist()
    assert split.promotion_effect.tolist() == [20.0, 0.0]


def test_reconcile_reports_how_far_the_rerun_is_from_the_production_forecast():
    key = {"store_nbr": [1, 1], "item_nbr": [5, 6], "week_start": pd.to_datetime(["2017-08-14"] * 2)}
    rerun = pd.DataFrame({**key, "forecast": [10.0, 20.004]})
    stored = pd.DataFrame({**key, "forecast": [10.0, 20.0]})
    got = ps.reconcile(rerun, stored)
    assert got["series_weeks"] == 2
    assert got["max_abs_diff_units"] == pytest.approx(0.004)
    assert got["share_within_0_01"] == 1.0
