"""Checks for the forecast value added ladder.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import forecast_value as fv
from src import promo_uplift as pu


def _fake(n=40, seed=3):
    rng = np.random.default_rng(seed)
    actual = rng.gamma(4, 5, size=(n, 2, 3)).astype("float32")
    weight = np.ones_like(actual)
    noise = {"naive": 0.60, "ma13_calendar": 0.40, "lgbm_history": 0.30, "lgbm_calendar": 0.25, "lgbm_promotion": 0.25}
    forecasts = {k: actual * (1 + rng.normal(0, v, actual.shape)).astype("float32") for k, v in noise.items()}
    return actual, forecasts, weight


def test_gain_is_the_drop_in_error_over_the_layer_before():
    actual, forecasts, weight = _fake()
    got = fv.ladder(actual, forecasts, weight, np.ones(actual.shape, dtype=bool))
    assert np.isnan(got.gain_points.iloc[0])
    assert got.gain_points.iloc[1:].tolist() == pytest.approx((-got.wape_pct.diff()).iloc[1:].tolist())
    assert got.gain_points.iloc[1] > 0                      # the benchmark beats repeating last week
    assert got.accuracy_pct.iloc[0] == pytest.approx(100 - got.wape_pct.iloc[0])


def test_ladder_only_scores_the_cells_in_the_mask():
    actual, forecasts, weight = _fake()
    mask = np.zeros(actual.shape, dtype=bool)
    mask[:10, 0, 0] = True
    got = fv.ladder(actual, forecasts, weight, mask)
    assert (got.series_weeks == 10).all()


def test_promo_days_are_read_in_the_week_being_forecast():
    promo = np.arange(20, dtype=float)[None, :] * np.ones((3, 1))
    promo[1] = promo[1] + 100
    got = fv.promo_days_for_cells(promo, rows=np.array([1, 2]), origin_idx=np.array([5, 9]), horizons=3)
    assert got.shape == (2, 2, 3)
    assert got[0, 0].tolist() == [106.0, 107.0, 108.0]      # origin week 5, so weeks 6 to 8 of series 1
    assert got[1, 1].tolist() == [10.0, 11.0, 12.0]


def test_slices_split_promoted_and_normal_weeks_by_horizon_and_band():
    horizon = np.broadcast_to(np.arange(1, 5)[None, None, :], (2, 1, 4))
    promo = np.array([[[0, 5, 2, np.nan]], [[0, 5, 2, 0]]], dtype=float)
    band = np.array([pu.BANDS[3], pu.BANDS[0]], dtype=object)
    m = fv.slice_masks(horizon, promo, band)
    assert m["Weeks 1 and 2, promoted"].tolist() == [[[False, True, False, False]]] * 2
    assert m["Weeks 1 and 2, heavy promoted"].sum() == 2
    assert m["Weeks 1 and 2, normal"].tolist() == [[[True, False, False, False]]] * 2
    assert m["Weeks 3 to 12, promoted"].sum() == 2          # the unknown week is in neither group
    assert m["Weeks 3 to 12, normal"].sum() == 1
    assert m[f"Weeks 1 and 2, promoted, {pu.BANDS[3]}"][0].sum() == 1
    assert m[f"Weeks 1 and 2, promoted, {pu.BANDS[3]}"][1].sum() == 0
