"""Checks for the S&OP option sizing.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import sop_options as so


def test_thinning_late_deliveries_to_zero_removes_them_all():
    delay = np.random.default_rng(0).integers(0, 3, size=(5, 10, 12)).astype(np.int8)
    assert so.thin_delays(delay, 0.0).max() == 0


def test_thinning_with_a_share_of_one_changes_nothing():
    delay = np.random.default_rng(0).integers(0, 3, size=(5, 10, 12)).astype(np.int8)
    assert np.array_equal(so.thin_delays(delay, 1.0), delay)


def test_halving_late_deliveries_roughly_halves_the_late_ones():
    delay = (np.random.default_rng(1).random((200, 100, 12)) < 0.3).astype(np.int8)
    kept = so.thin_delays(delay, 0.5)
    assert (kept > 0).sum() / (delay > 0).sum() == pytest.approx(0.5, abs=0.03)
    assert (kept[delay == 0] == 0).all()                     # an on time delivery stays on time


def test_stock_to_match_reads_between_the_points_of_the_sweep():
    options = pd.DataFrame({"ask": "Service target", "safety_stock_units": [100.0, 200.0, 300.0],
                            "lost_units_pct_of_demand": [10.0, 6.0, 4.0]})
    assert so.stock_to_match(options, 8.0) == pytest.approx(150.0)
    assert so.stock_to_match(options, 5.0) == pytest.approx(250.0)


def _risk():
    return pd.DataFrame({"item_nbr": range(1, 7), "family": list("AABBCC"), "lead_group": ["fresh", "ambient", "ambient", "hardlines", "fresh", "ambient"],
                         "safety_stock_units": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0], "expected_lost_units": [60.0, 50.0, 40.0, 30.0, 20.0, 10.0]})


def test_calendar_saving_skips_the_two_week_window_and_applies_the_share_elsewhere():
    net = pd.DataFrame({"window_weeks": [2, 3, 5] * 3, "plan_known_weeks": [4] * 3 + [8] * 3 + [12] * 3,
                        "net_saving_vs_two_weeks_pct": [0.5, 10.0, 20.0] * 3})
    out = so.calendar_lock_table(_risk(), net).set_index("calendar_locked_weeks_ahead")
    assert out.loc[4, "saved_fresh"] == 0.0                   # a 2 week window needs no longer calendar
    assert out.loc[4, "saved_ambient"] == pytest.approx(1100 * 0.10)
    assert out.loc[4, "saved_hardlines"] == pytest.approx(400 * 0.20)
    assert out.loc[4, "saved_pct_of_safety_stock"] == pytest.approx(100 * (110 + 80) / 2100)


def test_coverage_of_the_two_lists_together_is_at_least_either_alone():
    queue = pd.DataFrame({"item_nbr": [5, 6], "units_at_stake": [10.0, 5.0]})
    cov = so.watchlist_coverage(_risk(), queue, sizes=(2,)).set_index("list")
    both = cov.loc["Queue plus stockout list (top 2)", "share_of_expected_lost_units_pct"]
    assert both >= cov.loc["Stockout list (top 2)", "share_of_expected_lost_units_pct"]
    assert both >= cov.loc["Planner queue (top 100)", "share_of_expected_lost_units_pct"]
    assert cov.loc["Queue plus stockout list (top 2)", "items"] == 4
    assert both == pytest.approx(100 * (60 + 50 + 20 + 10) / 210)


def test_family_summary_compares_twelve_weeks_with_the_run_rate():
    weekly = pd.DataFrame({"family": ["A"] * 12, "week": range(1, 13), "forecast_units": [90.0] * 11 + [120.0],
                           "orders_units": [80.0] * 12, "run_rate_units": [100.0] * 12})
    weekly["forecast_vs_run_rate_pct"] = 100 * (weekly.forecast_units / weekly.run_rate_units - 1)
    out = so.family_summary(weekly).iloc[0]
    assert out.forecast_vs_run_rate_pct == pytest.approx(100 * (1110 / 1200 - 1))
    assert out.orders_vs_run_rate_pct == pytest.approx(100 * (960 / 1200 - 1))
    assert out.highest_forecast_week == 12


def test_ask_summary_reads_reaction_speed_against_the_unnoticed_rise():
    def row(ask, option, lost, units, stock):
        return {"ask": ask, "option": option, "fill_rate_pct": 100 - lost, "lost_units": units, "lost_units_pct_of_demand": lost,
                "safety_stock_units": stock}
    options = pd.DataFrame([row("Supplier delivery", "Late deliveries as simulated", 8.0, 80.0, 1000.0),
                            row("Reaction speed", "Demand 20% higher, not noticed", 14.0, 140.0, 1000.0),
                            row("Reaction speed", "Demand 20% higher, noticed after 1 week", 9.0, 90.0, 1000.0)])
    weekly = pd.DataFrame([{"ask": r.ask, "option": r.option, "week": w, "orders_units": o}
                           for r, o in zip(options.itertuples(), (100.0, 100.0, 150.0)) for w in range(1, 13)])
    phase5 = pd.DataFrame({"scenario": ["Base case"], "fill_rate_pct": [92.0], "lost_units_pct_of_demand": [8.0], "safety_stock_units": [1000.0]})
    orders_by = pd.DataFrame([[100.0] * 12], index=["Base case"])
    out = so.ask_summary(options, weekly, phase5, orders_by).set_index("option")
    quick = out.loc["Demand 20% higher, noticed after 1 week"]
    assert quick.units_recovered_vs_reference == pytest.approx(50.0)
    assert quick.extra_orders_12_weeks == pytest.approx(12 * 50.0)
    assert out.loc["Late deliveries as simulated", "extra_orders_12_weeks"] == 0.0
