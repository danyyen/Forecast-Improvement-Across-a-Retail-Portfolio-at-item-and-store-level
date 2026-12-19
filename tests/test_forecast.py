"""Checks for the forecasting code. The most important ones prove that nothing from
the future reaches a forecast.

    python -m pytest tests -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import config, metrics
from src import forecast_models as fm
from src.forecast_data import Panel, build_calendar

needs_calendar_files = pytest.mark.skipif(
    not (config.INTERIM / "holidays_events.parquet").exists() or not (config.INTERIM / "stores.parquet").exists(),
    reason="run python -m src.ingest first")


def test_wape_is_the_miss_as_a_share_of_units_sold():
    actual = np.array([100.0, 50.0, 50.0])
    forecast = np.array([110.0, 40.0, 50.0])
    assert metrics.wape(actual, forecast) == pytest.approx(20 / 200)


def test_bias_shows_the_direction_of_the_miss():
    actual = np.array([100.0, 100.0])
    assert metrics.bias(actual, np.array([120.0, 110.0])) == pytest.approx(0.15)
    assert metrics.bias(actual, np.array([80.0, 90.0])) == pytest.approx(-0.15)


def test_big_sellers_count_for_more_in_wape():
    actual = np.array([1000.0, 10.0])
    forecast = np.array([900.0, 20.0])          # off by 10% and by 100%
    assert metrics.wape(actual, forecast) == pytest.approx(110 / 1010)


def test_coverage_counts_outcomes_inside_the_range():
    actual = np.array([5.0, 15.0, 25.0, 35.0])
    assert metrics.coverage(actual, np.full(4, 10.0), np.full(4, 30.0)) == pytest.approx(0.5)


def test_simple_rules_ignore_everything_after_the_origin():
    rng = np.random.default_rng(0)
    y = rng.uniform(1, 50, size=(30, 114)).astype(np.float32)
    o = 80
    cal = pd.DataFrame({"holds_first": False, "closure_days": 0, "christmas_week": 0}, index=range(126))
    before = [fm.naive(y, o), fm.moving_average(y, o, 4), fm.moving_average(y, o, 13), fm.seasonal_naive(y, o),
              fm.aligned_seasonal_naive(y, cal, o)]
    y2 = y.copy()
    y2[:, o + 1:] = 9999.0
    after = [fm.naive(y2, o), fm.moving_average(y2, o, 4), fm.moving_average(y2, o, 13), fm.seasonal_naive(y2, o),
             fm.aligned_seasonal_naive(y2, cal, o)]
    for a, b in zip(before, after):
        np.testing.assert_array_equal(a, b)


@needs_calendar_files
def test_aligned_seasonal_naive_matches_the_pay_cycle_better_than_plain():
    cal, _ = build_calendar(pd.Timestamp("2015-06-08"), pd.Timestamp("2017-10-30"))
    holds = cal.holds_first.to_numpy()
    plain_miss = aligned_miss = 0
    for o in range(60, 114):
        ref = fm.aligned_reference_weeks(cal, o)
        assert (ref <= o).all(), "a reference week lies after the forecast origin"
        for k in range(fm.HORIZON):
            t = o + 1 + k
            plain_miss += int(holds[t - 52] != holds[t])
            aligned_miss += int(holds[ref[k]] != holds[t])
    assert aligned_miss < plain_miss * 0.5


@needs_calendar_files
def test_christmas_week_is_matched_to_last_christmas_week():
    cal, _ = build_calendar(pd.Timestamp("2015-06-08"), pd.Timestamp("2017-10-30"))
    xmas_2016 = int(np.flatnonzero(cal.christmas_week.to_numpy() * (cal.index.year == 2016))[0])
    o = xmas_2016 - 6
    ref = fm.aligned_reference_weeks(cal, o)
    target_k = xmas_2016 - o - 1
    assert cal.christmas_week.to_numpy()[ref[target_k]] == 1


def _toy_panel(n_series: int = 120) -> Panel:
    cal, local = build_calendar(pd.Timestamp("2015-06-08"), pd.Timestamp("2017-10-30"))
    weeks = pd.date_range("2015-06-08", "2017-08-07", freq="7D")
    rng = np.random.default_rng(3)
    y = rng.gamma(3.0, 5.0, size=(n_series, len(weeks))).astype(np.float32)
    promo = rng.integers(0, 8, size=y.shape).astype(np.float32)
    series = pd.DataFrame({"store_nbr": rng.choice([1, 2, 3, 4], n_series), "item_nbr": np.arange(n_series),
                           "family_code": rng.integers(0, 5, n_series).astype("int16"),
                           "store_type_code": rng.integers(0, 3, n_series).astype("int8"),
                           "cluster": rng.integers(1, 10, n_series), "perishable": rng.random(n_series) > 0.7})
    return Panel(series=series, weeks=weeks, y=y, y_filled=y.copy(), promo_days=promo, calendar=cal,
                 store_week_holidays=local)


@needs_calendar_files
def test_machine_learning_features_never_read_past_the_origin():
    """Scramble every sales value and promotion flag after the origin. No feature may move."""
    panel = _toy_panel()
    o, rows = 90, np.arange(len(panel.series))
    horizons = [1, 2, 4, 8, 12]
    base = fm.make_features(panel, rows, o, horizons)

    scrambled = _toy_panel()
    rng = np.random.default_rng(99)
    scrambled.y[:, o + 1:] = rng.uniform(500, 900, scrambled.y[:, o + 1:].shape)
    scrambled.y_filled[:, o + 1:] = scrambled.y[:, o + 1:]
    scrambled.promo_days[:, o + fm.PROMO_KNOWN_WEEKS + 1:] = 7.0       # promotions beyond the plan horizon
    other = fm.make_features(scrambled, rows, o, horizons)

    features = fm.VARIANTS["promotion"]
    pd.testing.assert_frame_equal(base[features].reset_index(drop=True), other[features].reset_index(drop=True))
    assert not np.allclose(base.target_ratio.fillna(0), other.target_ratio.fillna(0)), "the target should differ"


@needs_calendar_files
def test_promotions_are_only_known_two_weeks_ahead():
    panel = _toy_panel()
    out = fm.make_features(panel, np.arange(20), 90, [1, 2, 3, 6])
    known = out[out.horizon <= 2].promo_target
    unknown = out[out.horizon > 2].promo_target
    assert known.notna().all() and unknown.isna().all()


@needs_calendar_files
def test_training_rows_never_include_weeks_after_the_cutoff():
    panel = _toy_panel(60)
    cutoff = 85
    frame = fm.build_training_frame(panel, np.arange(60), cutoff, horizons=(1, 4, 12), step=6)
    assert frame.target_week.max() <= cutoff
    assert (frame.origin + frame.horizon == frame.target_week).all()


@needs_calendar_files
def test_the_earthquake_weeks_are_not_training_targets():
    panel = _toy_panel(60)
    frame = fm.build_training_frame(panel, np.arange(60), 100, horizons=(1, 4), step=3)
    quake = [int(panel.weeks.get_loc(d)) for d in pd.date_range("2016-04-11", "2016-05-16", freq="7D")]
    assert not frame.target_week.isin(quake).any()


def test_planning_range_holds_about_eight_in_ten_on_unseen_forecasts():
    """Calibrate the range on early forecasts, then judge it on later ones."""
    from src import intervals
    rng = np.random.default_rng(5)
    n = 40000
    scale = rng.uniform(5, 50, n)
    group = rng.choice(["steady", "variable"], n)
    band = rng.integers(0, 3, n)
    spread = np.where(group == "steady", 0.3, 0.6) * (1 + 0.1 * band)
    residual = rng.normal(0, spread)
    weight = np.ones(n)
    first, second = np.arange(n) < n // 2, np.arange(n) >= n // 2
    table = intervals.calibrate(residual[first], weight[first], group[first], band[first])
    forecast = np.full(n, 20.0)
    actual = forecast + residual * scale
    low, high = intervals.apply_range(forecast[second], scale[second], group[second], band[second], table)
    covered = metrics.coverage(actual[second], low, high)
    assert 0.76 < covered < 0.84


def test_weighted_quantile_respects_weights():
    from src import intervals
    values = np.array([1.0, 2.0, 3.0, 4.0])
    heavy_top = np.array([1.0, 1.0, 1.0, 100.0])
    assert intervals.weighted_quantile(values, heavy_top, 0.5) > 3.0
    assert intervals.weighted_quantile(values, np.ones(4), 0.5) == pytest.approx(2.5)


def test_pattern_uses_only_the_year_before_the_origin():
    y = np.vstack([np.full(100, 10.0), np.r_[np.zeros(60), np.full(40, 10.0)]]).astype(np.float32)
    before = fm.pattern_at_origin(y, 70)
    y2 = y.copy()
    y2[:, 71:] = 500.0
    assert (fm.pattern_at_origin(y2, 70) == before).all()


@needs_calendar_files
def test_calendar_adjustment_recovers_a_planted_pay_cycle_effect():
    cal, _ = build_calendar(pd.Timestamp("2015-06-08"), pd.Timestamp("2017-10-30"))
    n = 114
    x = cal.iloc[:n]
    true_first5, true_christmas = 0.02, 0.35
    level = 1000.0
    total = level * (1 + true_first5 * x.first5_days.to_numpy() + true_christmas * x.christmas_week.to_numpy())
    effects = fm.calendar_effects(total.astype(float), cal, 100)
    names = fm.CALENDAR_EFFECT_COLUMNS
    assert effects[names.index("first5_days")] == pytest.approx(true_first5, abs=0.006)
    assert effects[names.index("christmas_week")] == pytest.approx(true_christmas, abs=0.1)


@needs_calendar_files
def test_calendar_adjustment_ignores_weeks_after_the_origin():
    cal, _ = build_calendar(pd.Timestamp("2015-06-08"), pd.Timestamp("2017-10-30"))
    rng = np.random.default_rng(4)
    total = 1000 + rng.normal(0, 20, 114)
    changed = total.copy()
    changed[91:] = 99999.0
    np.testing.assert_allclose(fm.calendar_effects(total, cal, 90), fm.calendar_effects(changed, cal, 90))
    y = rng.uniform(5, 20, size=(10, 114)).astype(np.float32)
    y2 = y.copy()
    y2[:, 91:] = 99999.0
    effects = fm.calendar_effects(total, cal, 90)
    np.testing.assert_allclose(fm.calendar_adjusted_average(y, cal, effects, 90),
                               fm.calendar_adjusted_average(y2, cal, effects, 90))


class _StubResults:
    """Just enough of the backtest results to test how champions are chosen."""

    def __init__(self, actual, forecasts, pattern="steady"):
        self.actual = actual
        self.forecasts = forecasts
        self.weight = np.ones_like(actual)
        self.pattern = np.full(actual.shape, pattern, dtype=object)
        self.scored = np.isfinite(actual)

    def mask_for(self, models):
        m = self.scored.copy()
        for name in models:
            m &= np.isfinite(self.forecasts[name])
        return m


def _champion_for(forecasts):
    from src.backtest_analysis import choose_champions
    rng = np.random.default_rng(1)
    actual = rng.uniform(50, 150, size=(2000, 1, 1))
    stub = _StubResults(actual, {k: v(actual, rng) for k, v in forecasts.items()})
    return choose_champions(stub, list(forecasts))["steady"]


def test_a_complicated_method_must_beat_a_simple_one_by_more_than_a_point():
    pick = _champion_for({
        "ma13": lambda a, r: a + r.normal(0, 30, a.shape),               # error about 24%
        "theta": lambda a, r: a + r.normal(0, 29.5, a.shape),            # a hair better
    })
    assert pick == "ma13"


def test_a_clearly_better_complicated_method_is_chosen():
    pick = _champion_for({
        "ma13": lambda a, r: a + r.normal(0, 40, a.shape),
        "lgbm_promotion": lambda a, r: a + r.normal(0, 20, a.shape),
    })
    assert pick == "lgbm_promotion"


def test_a_method_that_leans_one_way_does_not_qualify():
    pick = _champion_for({
        "ma13": lambda a, r: a + r.normal(0, 30, a.shape),
        "sba": lambda a, r: a * 0.85 + r.normal(0, 15, a.shape),         # more accurate but 15% low
    })
    assert pick == "ma13"
