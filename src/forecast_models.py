"""Forecasting methods, simplest first.

Each simple method is a rule a planner could explain in one sentence.

    naive              next weeks look like last week
    moving average     next weeks look like the average of the last few weeks
    seasonal naive     next weeks look like the same weeks last year
    aligned seasonal   the same, but matched to the pay cycle and the Christmas week

The statistical methods (exponential smoothing, Theta, Croston and friends) come
from the statsforecast package. The machine learning part is in this file too, and
only runs after the simple methods have set the bar.

Everything here takes the history up to a forecast origin and nothing after it.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from src.forecast_data import Panel

HORIZON = 12
SEASON = 52


# ---------------------------------------------------------------------------
# Simple rules
# ---------------------------------------------------------------------------
def naive(y: np.ndarray, o: int, horizon: int = HORIZON) -> np.ndarray:
    """Repeat last week."""
    return np.repeat(y[:, o][:, None], horizon, axis=1)


def moving_average(y: np.ndarray, o: int, window: int, horizon: int = HORIZON) -> np.ndarray:
    """Average of the last `window` weeks."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        m = np.nanmean(y[:, max(0, o - window + 1): o + 1], axis=1)
    return np.repeat(m[:, None], horizon, axis=1)


def seasonal_naive(y: np.ndarray, o: int, horizon: int = HORIZON) -> np.ndarray:
    """The same week last year."""
    ref = o + np.arange(1, horizon + 1) - SEASON
    out = np.full((y.shape[0], horizon), np.nan, dtype=np.float32)
    ok = ref >= 0
    out[:, ok] = y[:, ref[ok]]
    return out


def aligned_reference_weeks(calendar: pd.DataFrame, o: int, horizon: int = HORIZON) -> np.ndarray:
    """For each forecast week, which week last year is the fairest comparison?

    The week that holds the 1st of the month, and the week that holds Christmas, move
    by a day or two from year to year. Take last year's week, or the one either side,
    whichever has the same pay cycle and closure pattern as the week being forecast.
    """
    holds = calendar.holds_first.to_numpy()
    closure = (calendar.closure_days.to_numpy() > 0)
    xmas = calendar.christmas_week.to_numpy() > 0
    chosen = np.empty(horizon, dtype=int)
    for k in range(horizon):
        t = o + 1 + k
        best, best_cost = t - SEASON, 99
        for shift in (0, -1, 1):
            c = t - SEASON + shift
            if c < 0 or c > o:
                continue
            cost = int(holds[c] != holds[t]) + int(closure[c] != closure[t]) + 2 * int(xmas[c] != xmas[t])
            if cost < best_cost:
                best, best_cost = c, cost
        chosen[k] = best
    return chosen


def aligned_seasonal_naive(y: np.ndarray, calendar: pd.DataFrame, o: int, horizon: int = HORIZON) -> np.ndarray:
    ref = aligned_reference_weeks(calendar, o, horizon)
    out = np.full((y.shape[0], horizon), np.nan, dtype=np.float32)
    ok = ref >= 0
    out[:, ok] = y[:, ref[ok]]
    return out


CALENDAR_EFFECT_COLUMNS = ["first5_days", "last2_days", "closure_days", "national_holiday_days", "christmas_week", "event_days"]
QUAKE_WEEKS = (pd.Timestamp("2016-04-11"), pd.Timestamp("2016-05-16"))


def calendar_effects(chain_total: np.ndarray, calendar: pd.DataFrame, o: int) -> np.ndarray:
    """How much does each calendar feature move a week, relative to its neighbours?

    The chain's weekly total is compared with the average of the 13 weeks before it,
    and that ratio is explained by the calendar: the first five days of a month,
    the last two, closure days, holidays, events and Christmas week. Each coefficient
    reads as a percentage lift per day or per week. Only weeks up to the origin are used.
    """
    t = np.arange(13, o + 1)
    trail = np.array([np.nanmean(chain_total[i - 13: i]) for i in t])
    ratio = chain_total[t] / trail
    x = calendar.iloc[t][CALENDAR_EFFECT_COLUMNS].to_numpy(dtype=float)
    quake = (calendar.index[t] >= QUAKE_WEEKS[0]) & (calendar.index[t] <= QUAKE_WEEKS[1])
    keep = np.isfinite(ratio) & ~quake
    design = np.column_stack([np.ones(keep.sum()), x[keep]])
    ridge = 1e-3 * np.eye(design.shape[1]); ridge[0, 0] = 0
    coef = np.linalg.solve(design.T @ design + ridge, design.T @ ratio[keep])
    return coef[1:] / coef[0]


def calendar_adjusted_average(y: np.ndarray, calendar: pd.DataFrame, effects: np.ndarray, o: int,
                              window: int = 13, horizon: int = HORIZON) -> np.ndarray:
    """A recent average with the pay cycle and holidays taken out, then put back for the weeks ahead."""
    x = calendar[CALENDAR_EFFECT_COLUMNS].to_numpy(dtype=float)
    factor = np.clip(1.0 + x @ effects, 0.5, 2.0)
    adjusted = y[:, max(0, o - window + 1): o + 1] / factor[max(0, o - window + 1): o + 1]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        level = np.nanmean(adjusted, axis=1)
    return level[:, None] * factor[o + 1: o + 1 + horizon][None, :]


# ---------------------------------------------------------------------------
# Statistical methods from statsforecast
# ---------------------------------------------------------------------------
def stats_models(names: list[str]):
    """Build the requested statsforecast models. Imported here so the simple rules need no extras."""
    from statsforecast.models import (ADIDA, IMAPA, TSB, AutoARIMA, AutoETS, AutoTheta, CrostonClassic, CrostonSBA,
                                      HoltWinters, SimpleExponentialSmoothingOptimized)
    catalogue = {
        "ses": lambda: SimpleExponentialSmoothingOptimized(alias="ses"),
        "ets": lambda: AutoETS(season_length=1, model="ZZN", alias="ets"),
        "theta": lambda: AutoTheta(season_length=1, alias="theta"),
        "croston": lambda: CrostonClassic(alias="croston"),
        "sba": lambda: CrostonSBA(alias="sba"),
        "tsb": lambda: TSB(alpha_d=0.2, alpha_p=0.2, alias="tsb"),
        "adida": lambda: ADIDA(alias="adida"),
        "imapa": lambda: IMAPA(alias="imapa"),
        "arima": lambda: AutoARIMA(season_length=1, alias="arima"),
        "holt_winters": lambda: HoltWinters(season_length=SEASON, error_type="A", alias="holt_winters"),
    }
    return [catalogue[n]() for n in names]


def long_frame(y_filled: np.ndarray, first_idx: np.ndarray, weeks: pd.DatetimeIndex, rows: np.ndarray, o: int) -> pd.DataFrame:
    """Series in the long layout statsforecast expects, each cut at the forecast origin."""
    ids, ds, vals = [], [], []
    for r in rows:
        start = first_idx[r]
        v = y_filled[r, start: o + 1]
        ids.append(np.full(len(v), r, dtype=np.int64))
        ds.append(weeks[start: o + 1].to_numpy())
        vals.append(v.astype(np.float64))
    return pd.DataFrame({"unique_id": np.concatenate(ids), "ds": np.concatenate(ds), "y": np.concatenate(vals)})


def run_statsforecast(y_filled: np.ndarray, first_idx: np.ndarray, weeks: pd.DatetimeIndex, rows: np.ndarray, o: int,
                      names: list[str], horizon: int = HORIZON, n_jobs: int = 8) -> dict[str, np.ndarray]:
    """Fit the named methods on every series up to origin `o` and forecast `horizon` weeks."""
    from statsforecast import StatsForecast
    train = long_frame(y_filled, first_idx, weeks, rows, o)
    sf = StatsForecast(models=stats_models(names), freq="W-MON", n_jobs=n_jobs)
    out = sf.forecast(df=train, h=horizon).reset_index()
    out["h"] = ((out.ds - weeks[o]).dt.days // 7).astype(int)
    pos = pd.Series(np.arange(len(rows)), index=rows)
    r_idx = pos.loc[out.unique_id.to_numpy()].to_numpy()
    result = {}
    for n in names:
        arr = np.full((len(rows), horizon), np.nan, dtype=np.float32)
        arr[r_idx, out.h.to_numpy() - 1] = np.clip(out[n].to_numpy(), 0, None)
        result[n] = arr
    return result


# ---------------------------------------------------------------------------
# Machine learning
# ---------------------------------------------------------------------------
HISTORY_FEATURES = ["lag0", "lag1", "lag2", "lag3", "mean4", "mean8", "mean13", "mean26", "std13", "zero_share13",
                    "trend4_13", "ly_aligned", "ly_plain", "ly_level13", "ly_season_ratio", "log_scale", "horizon",
                    "weeks_of_history"]
STATIC_FEATURES = ["family_code", "store_type_code", "cluster", "perishable"]
CALENDAR_FEATURES = ["first5_days", "last2_days", "closure_days", "national_holiday_days", "event_days", "holds_first",
                     "month", "week_of_year", "christmas_week", "weeks_to_christmas", "local_holiday_days"]
PROMO_FEATURES = ["promo_target", "promo_share13", "promo_origin"]

VARIANTS = {
    "history": HISTORY_FEATURES + STATIC_FEATURES,
    "calendar": HISTORY_FEATURES + STATIC_FEATURES + CALENDAR_FEATURES,
    "promotion": HISTORY_FEATURES + STATIC_FEATURES + CALENDAR_FEATURES + PROMO_FEATURES,
}
PROMO_KNOWN_WEEKS = 2     # promotions are agreed with the account about two weeks ahead


def _window_mean(y: np.ndarray, o: int, k: int) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return np.nanmean(y[:, max(0, o - k + 1): o + 1], axis=1)


def make_features(panel: Panel, rows: np.ndarray, o: int, horizons, promo_matrix: np.ndarray | None = None) -> pd.DataFrame:
    """Features for the given series at forecast origin `o`, one block per horizon.

    Only history up to week `o` is read, plus the calendar and the promotion plan,
    which are known ahead. The target is returned alongside and is the only thing
    that looks past `o`.
    """
    y = panel.y_filled
    y_obs = panel.y
    promo = panel.promo_days if promo_matrix is None else promo_matrix
    cal = panel.calendar
    sub = panel.series.iloc[rows]

    lag = {k: y[rows, o - k] if o - k >= 0 else np.full(len(rows), np.nan, dtype=np.float32) for k in range(4)}
    mean4, mean8 = _window_mean(y[rows], o, 4), _window_mean(y[rows], o, 8)
    mean13, mean26 = _window_mean(y[rows], o, 13), _window_mean(y[rows], o, 26)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        std13 = np.nanstd(y[rows][:, max(0, o - 12): o + 1], axis=1)
        zero13 = np.nanmean(y[rows][:, max(0, o - 12): o + 1] == 0, axis=1)
    scale = np.maximum(np.nan_to_num(mean13, nan=0.25), 0.25)
    first_seen = np.argmax(np.isfinite(y_obs[rows, : o + 1]), axis=1)
    history = (o - first_seen + 1).astype(np.float32)
    promo_share13 = np.nansum(promo[rows][:, max(0, o - 12): o + 1], axis=1) / (7 * 13)
    promo_origin = promo[rows, o]

    local = panel.store_week_holidays.reindex(sub.store_nbr.to_numpy()).to_numpy()
    blocks = []
    for h in horizons:
        t = o + h
        ref_aligned = aligned_reference_weeks(cal, o, horizon=h)[-1]
        ly_aligned = y[rows, ref_aligned] if ref_aligned >= 0 else np.full(len(rows), np.nan, dtype=np.float32)
        ly_plain = y[rows, t - SEASON] if t - SEASON >= 0 else np.full(len(rows), np.nan, dtype=np.float32)
        c0, c1 = max(0, t - SEASON - 6), t - SEASON + 7
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            ly_level = np.nanmean(y[rows][:, c0:c1], axis=1) if c1 > 0 else np.full(len(rows), np.nan)
        ly_ratio = ly_aligned / np.maximum(np.nan_to_num(ly_level, nan=0.25), 0.25)
        target = y_obs[rows, t] if t < y_obs.shape[1] else np.full(len(rows), np.nan, dtype=np.float32)
        feat = {
            "lag0": lag[0] / scale, "lag1": lag[1] / scale, "lag2": lag[2] / scale, "lag3": lag[3] / scale,
            "mean4": mean4 / scale, "mean8": mean8 / scale, "mean13": mean13 / scale, "mean26": mean26 / scale,
            "std13": std13 / scale, "zero_share13": zero13, "trend4_13": mean4 / scale,
            "ly_aligned": ly_aligned / scale, "ly_plain": ly_plain / scale, "ly_level13": ly_level / scale,
            "ly_season_ratio": ly_ratio, "log_scale": np.log(scale), "horizon": np.full(len(rows), h),
            "weeks_of_history": history,
            "family_code": sub.family_code.to_numpy(), "store_type_code": sub.store_type_code.to_numpy(),
            "cluster": sub.cluster.to_numpy(), "perishable": sub.perishable.to_numpy().astype(int),
        }
        week = cal.iloc[t]
        for c in ["first5_days", "last2_days", "closure_days", "national_holiday_days", "event_days", "month",
                  "week_of_year", "christmas_week", "weeks_to_christmas"]:
            feat[c] = np.full(len(rows), week[c])
        feat["holds_first"] = np.full(len(rows), int(week["holds_first"]))
        feat["local_holiday_days"] = local[:, t] if t < local.shape[1] else np.zeros(len(rows))
        known = h <= PROMO_KNOWN_WEEKS and t < promo.shape[1]
        feat["promo_target"] = promo[rows, t] if known else np.full(len(rows), np.nan)
        feat["promo_share13"] = promo_share13
        feat["promo_origin"] = promo_origin
        block = pd.DataFrame(feat)
        block["target_ratio"] = target / scale
        block["scale"] = scale
        block["row"] = rows
        block["origin"] = o
        block["target_week"] = t
        blocks.append(block)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=FutureWarning)
        out = pd.concat(blocks, ignore_index=True)
    out["trend4_13"] = out["mean4"] / out["mean13"].replace(0, np.nan)
    return out


def fit_gbm(train: pd.DataFrame, features: list[str], engine: str = "lightgbm", objective: str = "l2", seed: int = 7):
    """Fit one global model. The target is demand as a multiple of the series' recent level,
    and each row is weighted by that level, so the loss is the error in units.

    Squared error is used because it aims at the average week, which is what a stocking plan needs.
    The absolute error objective was tried and rejected: it aims at the typical week, which for
    sales sits well below the average, so the forecast leaned 15% low and trained five times slower.
    Poisson and Tweedie were within 0.3 points of squared error on validation dates that come
    before every scored date, so the simplest objective stays.
    """
    cats = [c for c in ("family_code", "store_type_code") if c in features]
    x = train[features]
    y = train.target_ratio.to_numpy()
    w = train.scale.to_numpy()
    if engine == "lightgbm":
        import lightgbm as lgb
        model = lgb.LGBMRegressor(objective="regression_l1" if objective == "l1" else "regression", n_estimators=250,
                                  learning_rate=0.06, num_leaves=63, min_child_samples=100, subsample=0.8,
                                  subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, max_bin=127, n_jobs=8,
                                  random_state=seed, verbose=-1)
        model.fit(x, y, sample_weight=w, categorical_feature=cats)
    else:
        import xgboost as xgb
        model = xgb.XGBRegressor(objective="reg:absoluteerror" if objective == "l1" else "reg:squarederror",
                                 n_estimators=250, learning_rate=0.06, max_depth=8, min_child_weight=100,
                                 subsample=0.8, colsample_bytree=0.8, tree_method="hist", n_jobs=8, random_state=seed)
        model.fit(x, y, sample_weight=w)
    return model


def predict_gbm(model, frame: pd.DataFrame, features: list[str]) -> np.ndarray:
    """Forecast in units, never below zero."""
    return np.clip(model.predict(frame[features]) * frame.scale.to_numpy(), 0, None)


TRAIN_HORIZONS = (1, 2, 3, 4, 6, 8, 10, 12)
MIN_HISTORY_FOR_TRAINING = 13


def build_training_frame(panel: Panel, rows: np.ndarray, last_known_week: int, horizons=TRAIN_HORIZONS, step: int = 4,
                         first_origin: int = 13) -> pd.DataFrame:
    """Training rows from every past origin whose forecast weeks are all known by `last_known_week`.

    A row for horizon h is built at origin o only when o + h is no later than the
    last week the model is allowed to know about, so training never touches the
    weeks being forecast. The earthquake weeks are left out as targets: they are a
    one off shock that no calendar or history could have predicted.
    """
    quake = [int(panel.weeks.get_loc(d)) for d in pd.date_range("2016-04-11", "2016-05-16", freq="7D")]
    parts = []
    for o in range(first_origin, last_known_week, step):
        usable = [h for h in horizons if o + h <= last_known_week]
        if not usable:
            continue
        block = make_features(panel, rows, o, usable)
        block = block[(block.weeks_of_history >= MIN_HISTORY_FOR_TRAINING) & block.target_ratio.notna()
                      & ~block.target_week.isin(quake)]
        parts.append(block)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=FutureWarning)
        out = pd.concat(parts, ignore_index=True)
    return out


def pattern_at_origin(y: np.ndarray, o: int) -> np.ndarray:
    """Steady, variable, occasional or lumpy, judged from the 52 weeks before the origin only."""
    from src import segment
    win = y[:, max(0, o - 51): o + 1]
    seen = np.isfinite(win)
    n = seen.sum(axis=1).astype(float)
    selling = (np.nan_to_num(win) > 0).sum(axis=1).astype(float)
    pos = np.where(win > 0, win, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        mean_nz = np.nanmean(pos, axis=1)
        sd_nz = np.nanstd(pos, axis=1, ddof=1)
    adi = pd.Series(np.where(selling > 0, n / np.maximum(selling, 1), np.nan))
    cv2 = pd.Series((sd_nz / mean_nz) ** 2)
    judged = pd.Series((n >= segment.COLD_START_WEEKS) & (selling > 1))
    out = segment.classify_pattern(adi.where(judged), cv2.where(judged))
    return out.fillna("steady").to_numpy()
