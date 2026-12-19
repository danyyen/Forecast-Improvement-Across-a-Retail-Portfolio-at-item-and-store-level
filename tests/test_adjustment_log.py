"""Checks for the planner adjustment log.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import adjustment_log as al


def _log():
    return pd.DataFrame({
        "adjustment_id": ["a1", "a2", "a3", "a4"],
        "logged_at": ["2017-08-08"] * 4, "planner": ["p1", "p1", "p2", "p2"],
        "item_nbr": [10, 10, 11, 12], "store_nbr": [np.nan, 5, np.nan, np.nan],
        "week_start": ["2017-08-14"] * 4,
        "statistical_forecast": [100.0, 40.0, 100.0, 100.0],
        "adjusted_forecast": [130.0, 30.0, 150.0, 80.0],
        "reason_code": ["promotion", "promotion", "new_item", "other"],
        "queue_rank": [1, 1, 2, np.nan], "note": [""] * 4})


def _actuals():
    return pd.DataFrame({
        "item_nbr": [10, 10, 11], "store_nbr": [5, 6, 7], "week_start": ["2017-08-14"] * 3,
        "actual": [45.0, 100.0, 70.0]})


def test_a_clean_log_has_no_problems_and_the_template_has_every_column():
    assert al.validate(_log()) == []
    assert list(al.empty_log().columns) == list(al.COLUMNS)
    assert al.empty_log().empty


def test_validate_catches_the_usual_mistakes():
    bad = _log()
    bad.loc[0, "reason_code"] = "gut feel"
    bad.loc[1, "adjusted_forecast"] = 40.0
    bad.loc[2, "week_start"] = "2017-08-15"
    got = " ".join(al.validate(bad))
    assert "unknown reason_code" in got
    assert "equals the statistical" in got
    assert "Monday" in got


def test_item_level_rows_score_against_units_added_over_stores_and_store_rows_against_their_store():
    rows = al.score_rows(_log(), _actuals()).set_index("adjustment_id")
    assert rows.loc["a1", "actual"] == pytest.approx(145.0)               # item 10, stores 5 and 6
    assert rows.loc["a2", "actual"] == pytest.approx(45.0)                # item 10 in store 5 only
    assert rows.loc["a3", "actual"] == pytest.approx(70.0)
    assert "a4" not in rows.index                                         # no actual for this row, so it is dropped


def test_an_override_is_right_when_it_moves_the_forecast_toward_what_sold():
    rows = al.score_rows(_log(), _actuals()).set_index("adjustment_id")
    assert bool(rows.loc["a1", "moved_toward_actual"])                    # 100 -> 130, actual 145
    assert bool(rows.loc["a2", "moved_toward_actual"]) is False           # 40 -> 30, actual 45
    assert bool(rows.loc["a3", "moved_toward_actual"]) is False           # 100 -> 150, actual 70
    assert rows.loc["a1", "error_removed"] == pytest.approx(45.0 - 15.0)


def test_summary_reports_value_added_in_points_and_negative_when_overrides_hurt():
    rows = al.score_rows(_log(), _actuals())
    by_reason = al.summarise(rows).set_index("group")
    assert by_reason.loc["promotion", "overrides"] == 2
    assert by_reason.loc["promotion", "hit_rate_pct"] == pytest.approx(50.0)
    assert by_reason.loc["new_item", "value_added_points"] < 0            # 100 -> 150 against 70 made it worse
    total = al.summarise(rows, by=None)
    assert total.value_added_points.iloc[0] == pytest.approx(
        100 * (rows.statistical_error.sum() - rows.adjusted_error.sum()) / rows.actual.sum())


def test_an_empty_log_scores_to_an_empty_summary():
    rows = al.score_rows(al.empty_log().assign(store_nbr=np.nan), _actuals())
    assert rows.empty
    assert al.summarise(rows).empty
