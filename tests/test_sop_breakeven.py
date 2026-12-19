"""Checks for the break even ratios.

    python -m pytest tests -q
"""
from __future__ import annotations

import pandas as pd
import pytest

from src import sop_breakeven as be


def _runs():
    rows = [("Service target", "95% for every item", 1000.0, 100.0), ("Service target", "97% for every item", 800.0, 160.0),
            ("Service target", "99% for every item", 700.0, 260.0), ("Service target", "90% for every item", 1200.0, 60.0)]
    return pd.DataFrame(rows, columns=["ask", "option", "lost_units", "safety_stock_units"])


def test_ratio_is_extra_stock_divided_by_sales_won_back():
    rows = {(r["option"], r["comparison"]): r for r in be.service_rows(_runs())}
    r = rows[("99% for every item", "against 95%")]
    assert r["units_per_unit_won_back"] == pytest.approx(160.0 / 300.0)
    assert r["sales_won_back_units"] == 300.0


def test_each_step_up_costs_more_stock_per_unit_won_back_when_returns_diminish():
    rows = {(r["option"], r["comparison"]): r for r in be.service_rows(_runs())}
    first = rows[("97% for every item", "step up from 95%")]["units_per_unit_won_back"]
    second = rows[("99% for every item", "step up from 97%")]["units_per_unit_won_back"]
    assert first == pytest.approx(60.0 / 200.0)
    assert second == pytest.approx(100.0 / 100.0)
    assert second > first


def test_a_lower_target_reads_as_a_saving_against_a_loss():
    r = [x for x in be.service_rows(_runs()) if x["option"].startswith("90%")][0]
    assert r["extra_safety_stock_units"] < 0 and r["sales_won_back_units"] < 0
    assert r["units_per_unit_won_back"] > 0
    assert "fewer" in r["reads_as"]


def test_delivery_row_compares_with_the_stock_that_buys_the_same_result():
    runs = pd.DataFrame([("Supplier delivery", "Late deliveries as simulated", 1000.0, 5.0), ("Supplier delivery", "Late deliveries halved", 800.0, 5.0)],
                        columns=["ask", "option", "lost_units", "safety_stock_units"])
    r = be.delivery_row(runs, pd.Series({"extra_safety_stock_units": 400.0}))
    assert r["sales_won_back_units"] == 200.0 and r["units_per_unit_won_back"] == pytest.approx(2.0)


def test_no_text_contains_a_price():
    text = " ".join(r["reads_as"] for r in be.service_rows(_runs()))
    assert "$" not in text and "price of" not in text


def test_ratio_uses_average_stock_held_when_the_runs_carry_it():
    runs = _runs()
    runs["average_stock_weeks_of_cover"] = [1.0, 1.2, 1.5, 0.8]
    rows = {(r["option"], r["comparison"]): r for r in be.service_rows(runs, weekly_forecast=100.0)}
    r = rows[("99% for every item", "against 95%")]
    assert r["units_per_unit_won_back"] == pytest.approx((1.5 - 1.0) * 100.0 / 300.0)   # average stock, not the target
    assert "on average" in r["reads_as"] and "safety stock target instead" in r["reads_as"]
