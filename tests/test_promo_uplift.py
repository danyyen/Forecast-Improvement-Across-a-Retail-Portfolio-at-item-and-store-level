"""Checks for the promotion uplift method, on fake shelves where the true effect is planted.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import promo_uplift as pu


def _fake_shelves(n_shelf=300, n_week=70, seed=5, timing_trap=False, light=0.30, heavy=0.80, dip=-0.10):
    """Weekly sales around a shelf level and a week level, with promotions planted on top.

    With `timing_trap` the promotions are placed in the busiest weeks, which is how real
    promotions are often scheduled. A method that ignores that credits the promotion with
    demand that was coming anyway.
    """
    rng = np.random.default_rng(seed)
    shelf_level = rng.normal(np.log(60), 0.6, n_shelf)
    week_level = rng.normal(0.0, 0.25, n_week)
    heavy_flag = np.zeros((n_shelf, n_week), dtype=bool)
    light_flag = np.zeros((n_shelf, n_week), dtype=bool)
    for s in range(n_shelf):
        pool = np.argsort(-week_level)[:25] if timing_trap else np.arange(n_week)
        for w in rng.choice(pool, size=6, replace=False):
            if 1 <= w < n_week - 1:
                heavy_flag[s, w] = True
        for w in rng.choice(pool, size=6, replace=False):
            if not heavy_flag[s, w]:
                light_flag[s, w] = True
    pre, post = pu.neighbour_flags(heavy_flag)
    effect = heavy * heavy_flag + light * light_flag + dip * (pre | post)
    log_units = shelf_level[:, None] + week_level[None, :] + effect + rng.normal(0, 0.15, (n_shelf, n_week))
    units = np.exp(log_units)
    s_idx, w_idx = np.meshgrid(np.arange(n_shelf), np.arange(n_week), indexing="ij")
    return pd.DataFrame({"shelf": s_idx.ravel(), "week": w_idx.ravel(), "units": units.ravel(),
                         "light": light_flag.ravel().astype(int), "heavy": heavy_flag.ravel().astype(int),
                         "pre": pre.ravel().astype(int), "post": post.ravel().astype(int)}), heavy_flag, light_flag


def test_neighbour_flags_mark_the_week_before_and_the_week_after_a_run():
    heavy = np.array([[0, 0, 1, 1, 0, 0, 0]], dtype=bool)
    pre, post = pu.neighbour_flags(heavy)
    assert pre.tolist() == [[False, True, False, False, False, False, False]]
    assert post.tolist() == [[False, False, False, False, True, False, False]]


def test_regression_recovers_a_planted_uplift_and_dip():
    df, *_ = _fake_shelves()
    est = pu.fit_uplift(df).set_index("effect")
    # the effects are planted on the log scale as +0.80 and +0.30, which is +123% and +35% in sales
    assert est.loc["heavy", "log_effect"] == pytest.approx(0.80, abs=0.05)
    assert est.loc["light", "log_effect"] == pytest.approx(0.30, abs=0.05)
    assert est.loc["pre", "log_effect"] == pytest.approx(-0.10, abs=0.05)
    assert est.loc["heavy", "low_pct"] < est.loc["heavy", "uplift_pct"] < est.loc["heavy", "high_pct"]


def test_week_effects_protect_against_promotions_placed_in_busy_weeks():
    """Promotions in the busiest weeks look better than they are unless the week is allowed for."""
    df, *_ = _fake_shelves(timing_trap=True)
    naive = pu.fit_uplift(df, week_effects=False).set_index("effect").loc["heavy", "log_effect"]
    careful = pu.fit_uplift(df, week_effects=True).set_index("effect").loc["heavy", "log_effect"]
    assert naive > 0.80 + 0.10                              # overstated by the timing
    assert careful == pytest.approx(0.80, abs=0.06)        # recovered once weeks are allowed for


def test_before_after_uses_only_normal_weeks_and_needs_four_of_them():
    y = np.full((2, 12), 100.0)
    promo = np.zeros((2, 12))
    y[:, 8] = 250.0
    promo[:, 8] = 5                                         # a heavy promotion starts in week 8
    y[1, 5:8] = 400.0
    promo[1, 5:8] = 2                                       # shelf 1: weeks 5 to 7 are light promoted, so not normal
    got = pu.before_after(y, promo, excluded_weeks=[])
    assert list(got.shelf) == [0, 1]                        # shelf 1 still has weeks 0 to 4 as normal
    assert got.ratio.tolist() == pytest.approx([2.5, 2.5])
    promo[1, :5] = 2                                        # now shelf 1 has no normal weeks before the promotion
    got = pu.before_after(y, promo, excluded_weeks=[])
    assert list(got.shelf) == [0]


def test_selling_bands_split_at_30_60_and_85_percent_of_weeks():
    share = np.array([0.0, 0.29, 0.30, 0.59, 0.60, 0.84, 0.85, 1.0, np.nan])
    got = list(pu.selling_band(share))
    assert got == [pu.BANDS[0], pu.BANDS[0], pu.BANDS[1], pu.BANDS[1], pu.BANDS[2], pu.BANDS[2], pu.BANDS[3], pu.BANDS[3], pu.BANDS[0]]


def test_category_names_read_the_way_a_person_would_write_them():
    assert pu.tidy_category("HOME AND KITCHEN II") == "Home and kitchen II"
    assert pu.tidy_category("GROCERY I") == "Grocery I"
    assert pu.tidy_category("LIQUOR,WINE,BEER") == "Liquor, wine, beer"
    assert pu.tidy_category("BREAD/BAKERY") == "Bread/bakery"


def test_run_position_separates_the_first_heavy_week_from_the_weeks_after_it():
    heavy = np.array([[0, 1, 1, 1, 0, 1, 0]], dtype=bool)
    df = pd.DataFrame({"shelf": 0, "week": np.arange(7), "units": 1.0})
    got = pu.run_position(df, heavy)
    assert got.heavy_start.tolist() == [0, 1, 0, 0, 0, 1, 0]
    assert got.heavy_later.tolist() == [0, 0, 1, 1, 0, 0, 0]


def test_extra_units_add_up_the_promoted_weeks_and_net_off_the_dip():
    df = pd.DataFrame({"units": [200.0, 100.0, 90.0], "light": [0, 0, 0], "heavy": [1, 0, 0],
                       "pre": [0, 0, 1], "post": [0, 0, 0]})
    effects = pd.DataFrame({"effect": ["heavy", "pre"], "log_effect": [np.log(2.0), np.log(0.9)]})
    got = pu.extra_units(df, effects)
    assert got["heavy"] == pytest.approx(200 - ((201 / 2.0) - 1))
    assert got["pre"] < 0
    assert got["net"] == pytest.approx(got["heavy"] + got["pre"])
