"""Checks for the measures used to score forecasts, with small numbers worked by hand.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import metrics


def test_a_slow_item_dominates_mape_and_barely_moves_wape():
    """A fast item misses by 10%, a slow item sells 2 and is forecast 4."""
    actual = np.array([1000.0, 2.0])
    forecast = np.array([900.0, 4.0])
    assert metrics.mape(actual, forecast) == pytest.approx((0.10 + 1.00) / 2)
    assert metrics.wape(actual, forecast) == pytest.approx(102 / 1002)


def test_mape_leaves_out_weeks_with_zero_sales():
    """A forecast of 50 in a week that sold nothing is an error MAPE cannot see. WAPE counts it."""
    actual = np.array([100.0, 0.0])
    forecast = np.array([100.0, 50.0])
    assert metrics.mape(actual, forecast) == pytest.approx(0.0)
    assert metrics.wape(actual, forecast) == pytest.approx(0.5)


def test_mape_rewards_a_forecast_that_is_cut_and_wape_does_not():
    """Weekly sales are noisy around a steady level. Cutting the forecast by 20% improves MAPE and
    worsens WAPE, and the forecast now leans 20% low. That is the trap in MAPE."""
    rng = np.random.default_rng(3)
    actual = rng.gamma(shape=4.0, scale=25.0, size=20000)       # averages 100, swings about 50%
    forecast = np.full_like(actual, 100.0)
    cut = forecast * 0.8
    assert metrics.mape(actual, cut) < metrics.mape(actual, forecast)
    assert metrics.wape(actual, cut) > metrics.wape(actual, forecast)
    assert metrics.bias(actual, cut) == pytest.approx(-0.20, abs=0.02)


def test_accuracy_is_one_minus_error_and_never_negative():
    assert metrics.accuracy(0.199) == pytest.approx(0.801)
    assert metrics.accuracy(1.16) == 0.0


def test_every_tested_method_has_a_plain_name_and_a_group():
    """The scoreboard names every method in words a planner would use."""
    from src import metric_check as mc

    assert set(mc.ALL_METHODS) == set(mc.METHOD_INFO)
    assert {group for group, _, _ in mc.METHOD_INFO.values()} == {"Simple rule", "Statistical", "Machine learning"}
    assert all(name and what for _, name, what in mc.METHOD_INFO.values())
    assert mc.MODEL in mc.METHOD_INFO and mc.BENCHMARK in mc.METHOD_INFO
