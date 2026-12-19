"""Checks for the inventory settings and simulated inputs.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import inventory_inputs as ii


def test_lead_group_follows_perishability_then_the_range():
    assert ii.lead_group("DAIRY", True) == "fresh"
    assert ii.lead_group("HOME AND KITCHEN I", False) == "hardlines"
    assert ii.lead_group("GROCERY I", False) == "ambient"
    assert ii.lead_group("PRODUCE", True) == "fresh"


def test_item_table_gives_each_item_a_lead_time_a_service_target_and_a_class():
    forecast_item = pd.DataFrame({"item_nbr": [1, 1, 2, 3], "family": ["DAIRY", "DAIRY", "GROCERY I", "LAWN AND GARDEN"],
                                  "abc": ["A", "A", "B", "C"], "treatment": ["x"] * 4, "perishable": [True, True, False, False]})
    segments = pd.DataFrame({"item_nbr": [1, 2], "xyz": ["X", "Y"], "active_stores": [50, 40]})
    t = ii.item_table(forecast_item, segments).set_index("item_nbr")
    assert t.loc[1, "sim_lead_time_weeks"] == 1 and t.loc[2, "sim_lead_time_weeks"] == 2 and t.loc[3, "sim_lead_time_weeks"] == 4
    assert (t.service_target == 0.95).all()                                  # one target for every class
    assert t.loc[3, "xyz"] == "Z"                                           # no class means the most uncertain one
    assert t.loc[3, "family"] == "Lawn and garden"


def test_promo_share_is_the_share_of_an_items_stores_with_a_promoted_day():
    codes = np.array([0, 0, 1, -1])
    promo = np.array([[0.0, 3.0], [5.0, 0.0], [np.nan, 2.0], [7.0, 7.0]])
    share = ii.item_promo_share(codes, 2, promo)
    assert share[0].tolist() == [0.5, 0.5]
    assert np.isnan(share[1, 0]) and share[1, 1] == 1.0                    # a shelf with no record is left out
    # the skipped shelf (code -1) does not count for anyone


def test_promoted_known_looks_only_at_the_two_weeks_after_the_order_date():
    share = np.zeros((2, 10))
    share[0, 4:6] = 0.5                                                     # item 0 is promoted in weeks 4 and 5
    share[1, 7:] = 1.0                                                      # item 1 only from week 7
    flag = ii.promoted_known(share, np.array([3, 5]))
    # at origin 3 the next two weeks are 4 and 5, at origin 5 they are 6 and 7 and item 1 starts promoting in week 7
    assert flag.tolist() == [[True, False], [False, True]]
    assert ii.promoted_known(share, 3).tolist() == [True, False]
    assert ii.promoted_known(share, 8).tolist() == [False, True]            # weeks 9 and 10 are all promoted for item 1


def test_the_class_targets_are_kept_only_as_a_comparison():
    assert ii.DIFFERENTIATED_TARGETS == {"A": 0.98, "B": 0.95, "C": 0.90}
    assert len(set(ii.SERVICE_TARGETS.values())) == 1


def test_start_stock_is_simulated_inside_its_ranges_and_repeatable():
    forecast = np.full((50, 12), 100.0)
    lead = np.array([1] * 20 + [2] * 20 + [4] * 10)
    on_hand, pipeline = ii.start_stock(forecast, lead)
    assert on_hand.min() >= 50.0 and on_hand.max() <= 200.0
    assert (pipeline[:20, 0] > 0).all() and (pipeline[:20, 1:] == 0).all()   # lead time 1 means one order on the way
    assert (pipeline[40:, :4] > 0).all() and (pipeline[40:, 4:] == 0).all()  # lead time 4 means four
    assert pipeline[pipeline > 0].min() >= 90.0 and pipeline.max() <= 110.0
    again, _ = ii.start_stock(forecast, lead)
    assert again.tolist() == on_hand.tolist()


def test_every_simulated_assumption_is_listed():
    table = ii.assumptions_table()
    text = " ".join(table.assumption)
    for key in ["sim_lead_time_weeks, fresh", "sim_lead_time_weeks, hardlines", "sim_delay_probabilities, ambient", "sim_start_cover_weeks",
                "service_targets"]:
        assert key in text
    for g in ii.LEAD_GROUPS.values():
        assert sum(g["sim_delay_probabilities"]) == pytest.approx(1.0)
