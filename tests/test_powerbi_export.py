"""Checks for the Power BI tables.

    python -m pytest tests -q
"""
from __future__ import annotations

import pandas as pd
import pytest

from src import config, powerbi_export as pb

# These three tests rebuild every table from the saved results, so they need the project outputs. A fresh clone (and CI) skips them.
needs_results = pytest.mark.skipif(not ((config.PROCESSED / "backtest" / "full_item_level.npz").exists() and (config.OUTPUTS / "sop" / "break_even_ratios.csv").exists()),
                                 reason="run the pipeline first")


def _tables():
    return {
        "dim_item": pd.DataFrame({"item_nbr": [1, 2]}),
        "dim_family": pd.DataFrame({"family": ["A", "B"]}),
        "dim_week": pd.DataFrame({"week_start": pd.to_datetime(["2017-08-07", "2017-08-14"])}),
        "fact_ok": pd.DataFrame({"item_nbr": [1], "family": ["A"], "week_start": ["2017-08-14"]}),
    }


def test_key_check_passes_when_every_key_exists():
    assert pb.check_keys(_tables()) == []


def test_key_check_names_the_table_with_an_unknown_item():
    t = _tables()
    t["fact_bad"] = pd.DataFrame({"item_nbr": [1, 99]})
    assert pb.check_keys(t) == ["fact_bad: item_nbr missing from dim_item"]


def test_family_names_match_across_spellings():
    df = pd.DataFrame({"family": ["Liquor, wine, beer", "LIQUOR,WINE,BEER"]})
    assert pb._upper_family(df).family.nunique() == 1


def test_week_table_marks_history_and_forecast():
    wk = pb.build_dim_week()
    assert wk.loc[wk.week_start == "2017-08-07", "period"].item() == "History"
    first = wk.loc[wk.week_start == "2017-08-14"].iloc[0]
    assert (first.period, first.forecast_week) == ("Forecast", 1)
    assert wk.forecast_week.max() == 12


@needs_results
def test_built_tables_hold_the_headline_numbers():
    tables = pb.build_all()
    assert pb.check_keys(tables) == []
    assert tables["fact_forecast"].forecast.sum() == pytest.approx(67.6e6, rel=0.001)
    acc = tables["fact_item_accuracy"]
    assert acc.abs_error_units.sum() / acc.units_scored.sum() == pytest.approx(0.21, abs=0.01)
    assert tables["fact_scenarios"].set_index("scenario").loc["Base case", "fill_rate_pct"] == pytest.approx(92.4, abs=0.05)


@needs_results
def test_horizon_accuracy_agrees_with_item_accuracy():
    tables = pb.build_all()
    h, a = tables["fact_item_horizon_accuracy"], tables["fact_item_accuracy"]
    assert sorted(h.weeks_ahead.unique()) == list(range(1, 13))
    assert h.abs_error_units.sum() == pytest.approx(a.abs_error_units.sum(), rel=1e-4)
    assert h.units_scored.sum() == pytest.approx(a.units_scored.sum(), rel=1e-4)
    assert h.duplicated(["item_nbr", "weeks_ahead"]).sum() == 0


@needs_results
def test_backtest_by_cycle_ties_to_item_accuracy():
    tables = pb.build_all()
    c, a = tables["fact_backtest_by_cycle"], tables["fact_item_accuracy"]
    assert c.forecast_date.nunique() == 8
    assert c.abs_error_units.sum() == pytest.approx(a.abs_error_units.sum(), rel=1e-4)
    assert c.actual_units.sum() == pytest.approx(a.units_scored.sum(), rel=1e-4)
    bias = (c.forecast_units.sum() - c.actual_units.sum()) / c.actual_units.sum()
    assert bias == pytest.approx(a.signed_error_units.sum() / a.units_scored.sum(), abs=1e-4)
    assert c.duplicated(["item_nbr", "forecast_date"]).sum() == 0
