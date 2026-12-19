"""Checks for the safety stock calibration.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import safety_stock as ss


def _backtest(n_items=400, n_origins=4, seed=2, n_promoted=None):
    """Items whose demand is a steady forecast times a gamma error, with a promoted half that errs more widely."""
    rng = np.random.default_rng(seed)
    forecast = np.full((n_items, n_origins, 12), 100.0)
    promoted = np.zeros((n_items, n_origins), dtype=bool)
    promoted[: (n_items // 2 if n_promoted is None else n_promoted)] = True
    shape = np.where(promoted, 2.0, 8.0)[:, :, None]
    actual = forecast * rng.gamma(shape, 1.0 / shape, size=forecast.shape)
    return ss.Backtest(ids=np.arange(n_items), actual=actual, forecast=forecast, origin_idx=np.arange(n_origins) * 4 + 10,
                       valid=np.ones((n_items, n_origins), dtype=bool), xyz=np.array(["X"] * n_items), abc=np.array(["A"] * n_items),
                       window=np.full(n_items, 3), promoted=promoted, share=np.zeros((n_items, 60)))


def test_window_totals_add_the_first_w_weeks():
    bt = _backtest()
    totals = ss.window_totals(bt, windows=(2, 3))
    assert totals[3][1][0, 0] == pytest.approx(300.0)
    assert totals[2][0][0, 0] == pytest.approx(bt.actual[0, 0, :2].sum())
    A, F = ss.own_window(bt, totals)
    assert F[0, 0] == pytest.approx(300.0)


def test_factor_is_the_service_quantile_of_the_ratio_less_one():
    bt = _backtest()
    totals = ss.window_totals(bt, windows=(3,))
    table = ss.SafetyTable(bt, totals, np.ones(4, dtype=bool))
    factor, n, fallback = table.factor("X", 3, False, 0.95)
    ratio = (totals[3][0] / totals[3][1])[~bt.promoted]
    assert factor == pytest.approx(np.quantile(ratio, 0.95) - 1)
    assert n == ratio.size and not fallback


def test_promoted_windows_need_more_stock_when_their_errors_are_wider():
    bt = _backtest()
    table = ss.SafetyTable(bt, ss.window_totals(bt, windows=(3,)), np.ones(4, dtype=bool))
    normal, _, _ = table.factor("X", 3, False, 0.95)
    promoted, _, _ = table.factor("X", 3, True, 0.95)
    assert promoted > 1.5 * normal


def test_a_group_with_too_few_windows_falls_back_to_the_wider_group():
    bt = _backtest(n_items=300, n_origins=2, n_promoted=30)     # 60 promoted windows, under the minimum of 100, and 600 in all
    table = ss.SafetyTable(bt, ss.window_totals(bt, windows=(3,)), np.ones(2, dtype=bool))
    factor, n, fallback = table.factor("X", 3, True, 0.95)
    assert fallback is True and n == 600                        # the pooled group of all windows was used
    assert factor == pytest.approx(table.factor("X", 3, None, 0.95)[0])


def test_when_no_group_has_enough_windows_no_stock_is_invented():
    bt = _backtest(n_items=40, n_origins=2)                     # 80 windows in all, under the minimum
    table = ss.SafetyTable(bt, ss.window_totals(bt, windows=(3,)), np.ones(2, dtype=bool))
    assert table.factor("X", 3, True, 0.95) == (0.0, 0, True)


def test_leave_one_date_out_never_lets_a_date_see_itself():
    bt = _backtest()
    totals = ss.window_totals(bt, windows=(3,))
    A, F = ss.own_window(bt, totals)
    p = np.full(400, 0.95)
    base = ss.leave_one_date_out(bt, totals, A, F, p)
    bt.actual[:, 3, :] *= 10.0                                  # date 3 turns extreme
    totals2 = ss.window_totals(bt, windows=(3,))
    A2, F2 = ss.own_window(bt, totals2)
    changed = ss.leave_one_date_out(bt, totals2, A2, F2, p)
    assert changed[:, 3].tolist() == pytest.approx(base[:, 3].tolist())      # date 3 is set by the other dates only
    assert changed[:, 0].mean() > base[:, 0].mean()                           # the other dates now see the extreme one


def test_service_from_reports_cycle_service_fill_rate_and_cover():
    bt = _backtest(n_items=2, n_origins=1)
    A = np.array([[300.0], [400.0]])
    F = np.array([[300.0], [300.0]])
    out = ss.service_from(bt, A, F, np.array([[0.0], [50.0]]))
    assert out["cycle_service"] == pytest.approx(0.5)                       # item 0 is covered, item 1 (400 against 350) is not
    assert out["fill_rate"] == pytest.approx(1 - 50.0 / 700.0)
    assert out["cover_weeks"] == pytest.approx(50.0 / 200.0)                # 50 units over 200 units of average weekly demand
