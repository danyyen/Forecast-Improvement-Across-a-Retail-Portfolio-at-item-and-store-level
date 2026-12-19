"""Checks for the planner override simulation.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import planner_sim as sim


def _cells(n=200, seed=1, lean=0.9):
    rng = np.random.default_rng(seed)
    actual = rng.gamma(5, 20, size=(n, 1, 1)).astype(float)
    forecast = actual * lean * (1 + rng.normal(0, 0.2, actual.shape))
    return actual, forecast, np.ones_like(actual), np.ones(actual.shape, dtype=bool)


def test_the_right_extreme_beats_no_override_and_the_wrong_extreme_is_worst():
    a, f, w, m = _cells()
    e = sim.override_errors(a, f, w, m, 0.10)
    assert e["right"] < e["none"] < e["wrong"]


def test_expected_error_is_the_straight_line_between_the_two_extremes():
    e = {"none": 0.30, "right": 0.25, "wrong": 0.40}
    assert sim.expected_error(e, 1.0) == pytest.approx(0.25)
    assert sim.expected_error(e, 0.0) == pytest.approx(0.40)
    assert sim.expected_error(e, 0.5) == pytest.approx(0.325)


def test_break_even_is_the_hit_rate_where_the_line_crosses_todays_error():
    e = {"none": 0.30, "right": 0.25, "wrong": 0.40}
    p = sim.break_even_hit_rate(e)
    assert p == pytest.approx((0.40 - 0.30) / (0.40 - 0.25))
    assert sim.expected_error(e, p) == pytest.approx(e["none"])


def test_a_forecast_that_leans_low_needs_a_lower_hit_rate_than_one_that_is_unbiased():
    a, f_low, w, m = _cells(lean=0.8)
    _, f_fair, _, _ = _cells(lean=1.0)
    low = sim.break_even_hit_rate(sim.override_errors(a, f_low, w, m, 0.10))
    fair = sim.break_even_hit_rate(sim.override_errors(a, f_fair, w, m, 0.10))
    assert low < fair
    assert fair > 0.5                                                      # even an unbiased forecast needs better than a coin toss


def test_rule_factor_is_what_sold_over_what_was_forecast_in_each_group_and_scales_the_forecast():
    actual = np.array([100.0, 100.0, 50.0, 50.0])
    forecast = np.array([80.0, 80.0, 50.0, 50.0])
    group = np.array(["heavy, daily seller", "heavy, daily seller", "light, daily seller", "light, daily seller"])
    f = sim.rule_factors(actual, forecast, np.ones(4), group, np.ones(4, dtype=bool))
    assert f["heavy, daily seller"] == pytest.approx(1.25)
    assert f["light, daily seller"] == pytest.approx(1.0)
    assert sim.apply_rule(forecast, group, f).tolist() == pytest.approx([100.0, 100.0, 50.0, 50.0])
    assert sim.apply_rule(forecast, np.array(["", "", "", ""]), f).tolist() == forecast.tolist()   # no group, no change


def test_daily_seller_at_an_origin_uses_only_the_weeks_up_to_that_origin():
    daily = np.zeros((1, 60), dtype=bool)
    daily[0, 30:] = True                                                    # starts selling daily at week 30, so only 10 of 26 weeks at origin 39
    got = sim.daily_at_origin(daily, np.array([0]), np.array([39, 59]))
    assert got.tolist() == [[False, True]]


def test_group_labels_combine_the_promotion_class_with_how_often_the_shelf_sells():
    promo = np.array([[[0.0, 5.0, 2.0, np.nan]]])
    is_daily = np.array([[True]])
    got = sim.group_labels(promo, is_daily)
    assert got.tolist() == [[["", "heavy, daily seller", "light, daily seller", ""]]]
