"""Checks for the scaled error and range scores.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import forecast_scores as fs


def test_naive_scale_is_the_average_week_to_week_move():
    y = np.array([[10.0, 12.0, 9.0, 13.0, 10.0]])                      # moves 2, 3, 4, 3, average 3
    scale = fs.naive_scale(y, np.array([0]), np.array([4]), weeks=4, min_moves=4)
    assert scale[0, 0] == pytest.approx(3.0)


def test_naive_scale_is_missing_for_a_flat_or_short_series():
    y = np.array([[5.0, 5.0, 5.0, 5.0, 5.0], [1.0, np.nan, np.nan, np.nan, 4.0]])
    scale = fs.naive_scale(y, np.array([0, 1]), np.array([4]), weeks=4, min_moves=3)
    assert np.isnan(scale).all()


def test_mase_of_a_forecast_that_misses_by_the_usual_move_is_one():
    actual = np.array([10.0, 10.0])
    forecast = np.array([13.0, 7.0])
    scale = np.array([3.0, 3.0])
    assert fs.mase(actual, forecast, scale, np.ones(2), np.ones(2, dtype=bool)) == pytest.approx(1.0)


def test_mase_leaves_out_series_with_no_scale():
    actual, forecast = np.array([10.0, 10.0]), np.array([13.0, 100.0])
    scale = np.array([3.0, np.nan])
    assert fs.mase(actual, forecast, scale, np.ones(2), np.ones(2, dtype=bool)) == pytest.approx(1.0)


def test_interval_score_is_the_width_when_the_outcome_is_inside():
    assert fs.interval_score(np.array([50.0]), np.array([40.0]), np.array([60.0]))[0] == pytest.approx(20.0)


def test_interval_score_penalises_a_miss_by_ten_times_the_distance_for_an_80_percent_range():
    # alpha is 0.2, so the penalty is 2 / 0.2 = 10 per unit outside
    assert fs.interval_score(np.array([70.0]), np.array([40.0]), np.array([60.0]))[0] == pytest.approx(20.0 + 10 * 10.0)
    assert fs.interval_score(np.array([35.0]), np.array([40.0]), np.array([60.0]))[0] == pytest.approx(20.0 + 10 * 5.0)


def test_pinball_loss_charges_q_above_and_one_minus_q_below():
    assert fs.pinball(np.array([110.0]), np.array([100.0]), 0.9)[0] == pytest.approx(9.0)
    assert fs.pinball(np.array([90.0]), np.array([100.0]), 0.9)[0] == pytest.approx(1.0)


def test_a_wider_range_with_the_same_coverage_scores_worse():
    y = np.array([50.0, 50.0, 50.0, 50.0])
    narrow = fs.range_scores(y, np.full(4, 40.0), np.full(4, 60.0), np.ones(4))
    wide = fs.range_scores(y, np.full(4, 10.0), np.full(4, 90.0), np.ones(4))
    assert narrow["share_inside_range"] == wide["share_inside_range"] == 1.0
    assert narrow["interval_score_pct_of_units"] < wide["interval_score_pct_of_units"]
