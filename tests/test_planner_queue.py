"""Checks for the planner queue.

    python -m pytest tests -q
"""
from __future__ import annotations

import pandas as pd
import pytest

from src import planner_queue as pq


def _inputs():
    forecast_item = pd.DataFrame({
        "item_nbr": [1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5],
        "horizon": [1, 2, 3, 1, 2, 1, 2, 1, 2, 1, 2],
        "forecast": [100.0, 100.0, 999.0, 50.0, 50.0, 200.0, 200.0, 10.0, 10.0, 80.0, 80.0],
        "low": [80.0, 80.0, 1.0, 30.0, 30.0, 150.0, 150.0, 4.0, 4.0, 60.0, 60.0],
        "high": [120.0, 120.0, 1.0, 70.0, 70.0, 250.0, 250.0, 16.0, 16.0, 100.0, 100.0],
        "family": ["DAIRY"] * 11, "abc": ["A"] * 11,
        "treatment": ["Planner owned"] * 3 + ["Automated, exceptions reviewed"] * 2 + ["Automated, exceptions reviewed"] * 2
                     + ["New item watch"] * 2 + ["Retire review"] * 2})
    split_item = pd.DataFrame({"item_nbr": [1, 1, 2], "week_start": ["a", "b", "a"], "promotion_effect": [30.0, 20.0, -5.0],
                               "stores_light": [2, 1, 0], "stores_heavy": [1, 1, 0]})
    check_list = pd.DataFrame({"item_nbr": [1, 1], "gap_units": [-40.0, 25.0]})
    accuracy = pd.DataFrame({"item_nbr": [3, 1], "lean": ["consistently low", "balanced"], "bias": [-0.25, 0.01]})
    return split_item, check_list, accuracy, forecast_item


def test_each_measure_is_in_units_and_only_the_first_two_weeks_count():
    e = pq.item_exposure(*_inputs()).set_index("item_nbr")
    assert e.loc[1, "forecast_2wk"] == pytest.approx(200.0)               # week 3 is ignored
    assert e.loc[1, "promotion_units"] == pytest.approx(50.0)
    assert e.loc[1, "check_gap_units"] == pytest.approx(65.0)             # absolute gaps are added
    assert e.loc[2, "promotion_units"] == 0.0                             # a negative effect is not an exposure
    assert e.loc[3, "lean_units"] == pytest.approx(400.0 * 0.25)
    assert e.loc[1, "lean_units"] == 0.0                                  # a balanced item has no lean exposure
    assert e.loc[4, "new_item_units"] == pytest.approx(12.0)              # (32 - 8) / 2, the half width of the two week range
    assert e.loc[5, "retire_units"] == pytest.approx(160.0)


def test_units_at_stake_is_the_largest_exposure_and_not_a_sum():
    e = pq.item_exposure(*_inputs()).set_index("item_nbr")
    assert e.loc[1, "units_at_stake"] == pytest.approx(65.0)              # the lift check gap beats 50 promotion units
    assert e.loc[1, "main_reason"] == "Lift looks off"
    assert e.loc[1, "reasons"] == "Lift looks off; Big promotion"
    assert e.loc[3, "main_reason"] == "Forecast leans"
    assert e.loc[3, "reasons"] == "Forecast leans low on past dates"


def test_queue_is_ranked_by_units_at_stake_and_cut_to_the_length():
    e = pq.item_exposure(*_inputs())
    q = pq.build_queue(e, length=3)
    assert list(q["rank"]) == [1, 2, 3]
    assert q.units_at_stake.is_monotonic_decreasing
    assert len(q) == 3
    assert 2 not in list(q.item_nbr)                                      # item 2 has nothing at stake


def test_a_promotion_in_a_category_without_a_clean_read_carries_a_warning():
    e = pq.item_exposure(*_inputs())
    q = pq.build_queue(e, no_clean_read={"Dairy"})
    with_promo = q.set_index("item_nbr")
    assert with_promo.loc[1, "lift_note"].startswith("No clean read")
    assert with_promo.loc[3, "lift_note"] == ""                           # item 3 has no promotion units
    coverage = pd.DataFrame({"category": ["Produce", "Dairy"], "heavy_weeks_on_daily_sellers": [0.0, 14617.0]})
    assert pq.categories_without_a_clean_read(coverage) == {"Produce"}


def test_coverage_curve_rises_to_the_share_held_by_the_top_items():
    e = pq.item_exposure(*_inputs())
    cov = pq.coverage_curve(e)
    assert cov.share_of_units_at_stake_pct.is_monotonic_increasing
    assert cov.share_of_units_at_stake_pct.iloc[-1] == pytest.approx(100.0)
