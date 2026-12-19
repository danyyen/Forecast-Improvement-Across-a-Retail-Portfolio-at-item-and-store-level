"""Checks for the calendar value replay.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import calendar_value as cv


def _sample(n_series=20, n_origins=2):
    item = np.repeat(np.arange(5), n_series // 5)                      # 5 items with 4 stores each
    return {"item_nbr": item, "eligible": np.ones((n_series, n_origins), dtype=bool)}


def test_stores_are_added_up_to_items_on_cells_scored_for_every_calendar_length():
    sample = _sample()
    actual = np.full((20, 2, 12), 10.0)
    f2 = np.full((20, 2, 12), 9.0)
    f8 = np.full((20, 2, 12), 11.0)
    f8[0, 0, 0] = np.nan                                               # one store week is unscored for the longer calendar
    ids, item_actual, item_forecast = cv.item_arrays(sample, actual, {2: f2, 8: f8})
    assert len(ids) == 5
    assert item_actual[0, 0, 0] == pytest.approx(30.0)                 # 3 stores, the unscored cell is left out of everything
    assert item_forecast[2][0, 0, 0] == pytest.approx(27.0)
    assert item_forecast[8][0, 0, 0] == pytest.approx(33.0)
    assert item_actual[0, 0, 1] == pytest.approx(40.0)


def test_a_forecast_that_leans_low_needs_more_safety_stock_than_one_that_does_not():
    rng = np.random.default_rng(1)
    A = rng.gamma(20, 15, size=(300, 2))
    mask = np.ones(A.shape, dtype=bool)
    low = cv.safety_for(A, A * 0.8 * (1 + rng.normal(0, 0.05, A.shape)), mask)
    fair = cv.safety_for(A, A * (1 + rng.normal(0, 0.05, A.shape)), mask)
    assert low["safety_stock_pct_of_demand"] > fair["safety_stock_pct_of_demand"]
    assert fair["cycle_service"] == pytest.approx(0.95, abs=0.02)


def test_a_longer_calendar_that_removes_the_lean_shows_a_saving_in_promoted_windows():
    rng = np.random.default_rng(4)
    n_items, n_origins = 80, 2
    actual_item = np.full((n_items, n_origins, 12), 100.0) * rng.gamma(6, 1 / 6, size=(n_items, n_origins, 12))
    sample = {"item_nbr": np.arange(n_items), "eligible": np.ones((n_items, n_origins), dtype=bool)}
    share = np.full((n_items, 40), 0.5)                                # every window is promoted
    f2 = np.full_like(actual_item, 70.0)                               # the short calendar leans 30% low
    f12 = np.full_like(actual_item, 100.0)
    out = cv.calendar_value(sample, actual_item, {2: f2, 12: f12}, share, np.array([5, 9]), windows=(3,))
    promoted = out[(out.reading == "promoted windows")].set_index("plan_known_weeks")
    assert promoted.loc[12, "safety_stock_pct_of_demand"] < promoted.loc[2, "safety_stock_pct_of_demand"]
    assert promoted.loc[12, "saving_vs_two_weeks_pct"] > 0
    assert promoted.loc[2, "saving_vs_two_weeks_pct"] == pytest.approx(0.0)


def test_the_net_saving_adds_promoted_and_normal_windows_in_units():
    table = pd.DataFrame({"window_weeks": [3, 3, 3, 3], "plan_known_weeks": [2, 2, 8, 8],
                          "reading": ["promoted windows", "normal windows"] * 2,
                          "demand_units": [100.0, 300.0, 100.0, 300.0], "safety_units": [60.0, 90.0, 40.0, 100.0]})
    net = cv.net_saving(table).set_index("plan_known_weeks")
    assert net.loc[2, "safety_units"] == pytest.approx(150.0) and net.loc[8, "safety_units"] == pytest.approx(140.0)
    assert net.loc[8, "net_saving_vs_two_weeks_pct"] == pytest.approx(100 * (1 - 140.0 / 150.0))
    assert net.loc[2, "net_saving_vs_two_weeks_pct"] == pytest.approx(0.0)
