"""Checks for the inventory simulation.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pytest

from src import inventory_sim as sim
from src import safety_stock as ss


def _steady(n=1, runs=3, T=12, lead=1, on_hand=100.0, forecast=100.0):
    F = np.full((n, T), forecast)
    pipeline = np.zeros((n, T))
    pipeline[:, :lead] = forecast
    args = dict(F=F, lead_policy=np.full(n, lead), lead_real=np.full(n, lead), factor=np.zeros(n), on_hand0=np.full(n, on_hand),
                pipeline0=pipeline, ratio=np.ones((n, runs, T), dtype=np.float32), delay=np.zeros((n, runs, T), dtype=np.int8))
    return args


def test_steady_demand_with_the_forecast_met_exactly_never_runs_out():
    res = sim.simulate(**_steady())
    assert res["shortage"].max() < 1e-9
    assert res["demand"].mean() == pytest.approx(100.0)
    assert res["ordered"][:, :, 3:].mean() == pytest.approx(100.0, rel=0.05)         # once settled, it orders what sells


def test_demand_above_the_forecast_that_nobody_notices_causes_stockouts():
    calm = sim.simulate(**_steady())
    surge = sim.simulate(**_steady(), demand_multiplier=1.5)
    assert surge["shortage"].sum() > calm["shortage"].sum() + 100


def test_noticing_the_rise_cuts_the_shortage():
    blind = sim.simulate(**_steady(), demand_multiplier=1.5)
    aware = sim.simulate(**_steady(), demand_multiplier=1.5, notice_week=1)
    assert aware["shortage"].sum() < blind["shortage"].sum()


def test_a_longer_lead_time_that_the_policy_does_not_know_about_causes_stockouts_and_planning_for_it_helps():
    base = _steady(lead=1)
    surprised = dict(base, lead_real=np.full(1, 3))                                  # real lead 3 weeks, policy still thinks 1
    informed = dict(base, lead_real=np.full(1, 3), lead_policy=np.full(1, 3))
    short_surprised = sim.simulate(**surprised)["shortage"].sum()
    short_informed = sim.simulate(**informed)["shortage"].sum()
    assert short_surprised > 100
    assert short_informed < short_surprised


def test_a_late_delivery_delays_the_arrival_by_the_delay():
    a = _steady(lead=1, runs=2)
    a["delay"][:, :, 0] = 2                                                          # the first order is two weeks late
    late = sim.simulate(**a)
    on_time = sim.simulate(**_steady(lead=1, runs=2))
    assert late["shortage"].sum() >= on_time["shortage"].sum()


def test_safety_stock_in_the_target_raises_the_stock_held():
    lean = sim.simulate(**_steady())
    padded = dict(_steady(), factor=np.array([0.5]))
    safe = sim.simulate(**padded)
    assert safe["stock_left"].mean() > lean["stock_left"].mean()


def test_error_runs_are_drawn_from_the_matching_pool_and_repeat_with_the_seed():
    pools = {("X", False): np.full((200, 12), 1.1, dtype=np.float32), ("X", True): np.full((200, 12), 2.0, dtype=np.float32),
             ("X", None): np.full((200, 12), 1.0, dtype=np.float32), (None, None): np.full((200, 12), 1.0, dtype=np.float32),
             ("Y", False): np.full((200, 12), 0.5, dtype=np.float32), ("Y", True): np.full((200, 12), 0.5, dtype=np.float32),
             ("Y", None): np.full((200, 12), 0.5, dtype=np.float32), ("Z", False): np.full((200, 12), 0.5, dtype=np.float32),
             ("Z", True): np.full((200, 12), 0.5, dtype=np.float32), ("Z", None): np.full((200, 12), 0.5, dtype=np.float32)}
    xyz = np.array(["X", "X"])
    promoted = np.array([False, True])
    got = sim.sample_ratios(np.random.default_rng(1), pools, xyz, promoted, runs=4)
    assert got.shape == (2, 4, 12)
    assert (got[0] == pytest.approx(1.1)) and (got[1] == pytest.approx(2.0))
    again = sim.sample_ratios(np.random.default_rng(1), pools, xyz, promoted, runs=4)
    assert (again == got).all()


def test_delays_follow_each_groups_probabilities():
    groups = np.array(["fresh"] * 400 + ["hardlines"] * 400)
    d = sim.draw_delays(np.random.default_rng(3), groups, runs=50, weeks=12)
    assert d.min() == 0 and d.max() == 2
    assert (d[:400] == 0).mean() == pytest.approx(0.90, abs=0.02)
    assert (d[400:] == 0).mean() == pytest.approx(0.70, abs=0.02)
    assert (d[400:] == 2).mean() == pytest.approx(0.10, abs=0.02)


def test_pools_hold_only_complete_runs_and_cap_extremes():
    n, k = 300, 2
    forecast = np.full((n, k, 12), 10.0)
    actual = np.full((n, k, 12), 10.0)
    actual[0, 0, 0] = 10_000.0                                                       # a wild week
    forecast[1, 0, 5] = 0.0                                                          # a week with no forecast, so the run is unusable
    bt = ss.Backtest(ids=np.arange(n), actual=actual, forecast=forecast, origin_idx=np.array([10, 14]),
                     valid=np.ones((n, k), dtype=bool), xyz=np.array(["X"] * n), abc=np.array(["A"] * n), window=np.full(n, 3),
                     promoted=np.zeros((n, k), dtype=bool), share=np.zeros((n, 40)))
    pools = sim.demand_pools(bt)
    assert len(pools[("X", False)]) == n * k - 1
    assert pools[("X", False)].max() == pytest.approx(sim.RATIO_CAP)


def test_the_diagnostic_switches_remove_late_deliveries_and_start_the_stock_at_target():
    names = {sc.name: sc for sc in sim.DIAGNOSTICS}
    assert names["Demand error only"].on_time and names["Demand error only"].start_at_target
    assert names["Plus a simulated starting stock"].on_time and not names["Plus a simulated starting stock"].start_at_target
    assert not any(sc.on_time or sc.start_at_target for sc in sim.SCENARIOS)


def test_orders_in_whole_lots_are_always_a_multiple_of_the_lot():
    lot = np.array([40.0])
    res = sim.simulate(**_steady(runs=2), demand_multiplier=1.3, lot=lot)
    ordered = res["ordered"]
    assert np.allclose(ordered / 40.0, np.round(ordered / 40.0))
    assert (ordered > 0).any()


def test_lots_never_order_less_than_the_unrounded_policy_and_leave_stock_higher():
    plain = sim.simulate(**_steady(runs=2), demand_multiplier=1.3)
    lots = sim.simulate(**_steady(runs=2), demand_multiplier=1.3, lot=np.array([150.0]))
    assert lots["ordered"].sum() >= plain["ordered"].sum() - 1e-6
    assert lots["stock_left"].mean() >= plain["stock_left"].mean() - 1e-6


def test_no_lot_gives_the_same_result_as_before():
    a = sim.simulate(**_steady(runs=2))
    b = sim.simulate(**_steady(runs=2), lot=None)
    assert np.array_equal(a["ordered"], b["ordered"])
