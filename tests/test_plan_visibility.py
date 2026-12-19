"""Checks for the plan visibility what-if.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import plan_visibility as pv


def _fake(n=60, seed=4):
    rng = np.random.default_rng(seed)
    actual = rng.gamma(4, 5, size=(n, 1, 12)).astype("float32")
    weight = np.ones_like(actual)
    # a longer plan gives a closer forecast
    forecasts = {k: actual * (1 + rng.normal(0, 0.5 / k, actual.shape)).astype("float32") for k in (2, 4, 12)}
    return actual, weight, forecasts


def test_masks_split_promoted_and_normal_weeks_by_how_far_ahead():
    horizon = np.broadcast_to(np.arange(1, 13)[None, None, :], (1, 1, 12))
    promo = np.array([[[0, 3, 5, 0, 2, 7, 0, 1, 0, 6, np.nan, 2]]], dtype=float)
    m = pv.visibility_masks(horizon, promo)
    assert m["Weeks 1 and 2, promoted"].sum() == 1
    assert m["Weeks 3 to 12, promoted"].sum() == 6          # the unknown week 11 is in no group
    assert m["Weeks 3 to 12, heavy promoted"].sum() == 3
    assert m["Weeks 3 and 4, promoted"].sum() == 1
    assert m["Weeks 5 to 8, promoted"].sum() == 3
    assert m["Weeks 9 to 12, promoted"].sum() == 2
    assert m["Weeks 3 to 12, normal"].sum() == 3


def test_gain_is_measured_against_the_shortest_plan_and_is_zero_for_that_run():
    actual, weight, forecasts = _fake()
    scored = np.ones(actual.shape, dtype=bool)
    masks = {"All weeks": np.ones(actual.shape, dtype=bool)}
    got = pv.compare(actual, weight, forecasts, scored, masks)
    by = got.set_index("plan_known_weeks")
    assert by.loc[2, "gain_points"] == pytest.approx(0.0)
    assert by.loc[12, "gain_points"] > by.loc[4, "gain_points"] > 0
    assert by.loc[12, "accuracy_pct"] == pytest.approx(100 - by.loc[12, "wape_pct"])
    assert by.loc[2, "share_of_units_pct"] == pytest.approx(100.0)


def test_only_cells_scored_for_every_run_count():
    actual, weight, forecasts = _fake()
    scored = np.ones(actual.shape, dtype=bool)
    scored[:30] = False
    masks = {"All weeks": np.ones(actual.shape, dtype=bool)}
    got = pv.compare(actual, weight, forecasts, scored, masks)
    assert (got.series_weeks == scored.sum()).all()
