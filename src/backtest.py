"""Rolling backtest: forecast as if it were each of eight past dates, then compare with what happened.

At every forecast origin a method sees only the weeks up to that date. It forecasts
the next 12 weeks, and the forecast is scored against the weeks that followed. The
origins are four weeks apart, so they cover Christmas, paydays and ordinary months.

Simple methods run first. The statistical methods run next. Machine learning runs
last, on exactly the same series and dates, so every comparison is like for like.

    python -m src.backtest simple      # naive, averages, same week last year
    python -m src.backtest stats       # exponential smoothing, Theta, Croston family
    python -m src.backtest ml          # LightGBM and XGBoost, in three steps
    python -m src.backtest arima       # a small sample, to show what ARIMA costs

Results are cached in data/processed/backtest so each stage can be run on its own.
"""
from __future__ import annotations

import sys
import time

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import forecast_models as fm
from src.forecast_data import Panel, load_panel, origin_index

ORIGINS = ["2016-10-31", "2016-11-28", "2016-12-26", "2017-01-23", "2017-02-20", "2017-03-20", "2017-04-17", "2017-05-15"]
H = fm.HORIZON
OUT = config.PROCESSED / "backtest"
SAMPLE_ITEMS = {"A": 300, "B": 200, "C": 150}      # items drawn per importance class, with all their stores
MIN_HISTORY_WEEKS = 52
TRAIN_SERIES = 12000
SEED = 2017


def first_observed(panel: Panel) -> np.ndarray:
    seen = np.isfinite(panel.y)
    first = np.argmax(seen, axis=1)
    first[~seen.any(axis=1)] = panel.y.shape[1]
    return first


def eligible_at(panel: Panel, rows: np.ndarray, o: int, first_idx: np.ndarray, min_history: int = MIN_HISTORY_WEEKS) -> np.ndarray:
    """Series a planner would really have forecast at origin `o`, judged only on data up to `o`.

    Needs `min_history` weeks of history, nearly every week observed, no long hole, and a
    sale in the last 8 weeks. A series that stops selling later is still included, because
    no one knows that on the day.
    """
    y, yf = panel.y[rows, : o + 1], panel.y_filled[rows, : o + 1]
    long_enough = first_idx[rows] <= o - (min_history - 1)
    window = slice(max(0, o - 51), o + 1)
    cols = np.arange(o + 1)[None, :]
    inside = cols >= first_idx[rows][:, None]
    in_window = inside[:, window]
    seen = np.isfinite(y[:, window]) & in_window
    mostly_seen = seen.sum(axis=1) >= 0.9 * np.maximum(in_window.sum(axis=1), 1)
    no_hole = ~(np.isnan(yf) & inside).any(axis=1)
    sold_recently = np.nan_to_num(y[:, o - 7: o + 1]).sum(axis=1) > 0
    return long_enough & mostly_seen & no_hole & sold_recently


def build_sample(panel: Panel, first_idx: np.ndarray, origin_idx: list[int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Draw whole items, with every store that sells them, so item level accuracy can be measured too.

    Returns the series rows, the sampling weight of each row, and its eligibility at each origin.
    """
    rng = np.random.default_rng(SEED)
    series = panel.series
    all_rows = np.arange(len(series))
    elig_any = np.zeros(len(series), dtype=bool)
    for o in origin_idx:
        elig_any |= eligible_at(panel, all_rows, o, first_idx)
    pool = series[elig_any]
    items = pool.groupby("item_nbr").agg(abc=("item_abc", "first"), n=("store_nbr", "size"))
    items = items[items.abc.isin(SAMPLE_ITEMS) & (items.n >= 5)]
    picked, item_weight = [], {}
    for cls, k in SAMPLE_ITEMS.items():
        pop = items[items.abc == cls].index.to_numpy()
        take = rng.choice(pop, size=min(k, len(pop)), replace=False)
        picked.extend(take)
        for i in take:
            item_weight[i] = len(pop) / len(take)
    rows = all_rows[elig_any & series.item_nbr.isin(picked).to_numpy()]
    weights = series.item_nbr.iloc[rows].map(item_weight).to_numpy().astype(np.float32)
    elig = np.stack([eligible_at(panel, rows, o, first_idx) for o in origin_idx], axis=1)
    return rows, weights, elig


def actuals(panel: Panel, rows: np.ndarray, origin_idx: list[int]) -> np.ndarray:
    """What happened in the 12 weeks after each origin. NaN where the week was blank or unknown."""
    out = np.full((len(rows), len(origin_idx), H), np.nan, dtype=np.float32)
    for k, o in enumerate(origin_idx):
        out[:, k, :] = panel.y[rows, o + 1: o + 1 + H]
    return out


def _save(name: str, **arrays) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{name}.npz", **arrays)


def _load(name: str) -> dict:
    with np.load(OUT / f"{name}.npz", allow_pickle=True) as f:
        return {k: f[k] for k in f.files}


def setup() -> tuple[Panel, np.ndarray, list[int], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    panel = load_panel(duckdb.connect())
    first_idx = first_observed(panel)
    origin_idx = [origin_index(panel, o) for o in ORIGINS]
    rows, weights, elig = build_sample(panel, first_idx, origin_idx)
    act = actuals(panel, rows, origin_idx)
    # What a planner could say about each series on each forecast date, from the history up to that date.
    pattern = np.stack([fm.pattern_at_origin(panel.y[rows], o) for o in origin_idx], axis=1)
    scale = np.stack([np.maximum(np.nan_to_num(fm._window_mean(panel.y_filled[rows], o, 13), nan=0.25), 0.25)
                      for o in origin_idx], axis=1).astype(np.float32)
    info = panel.series.iloc[rows]
    OUT.mkdir(parents=True, exist_ok=True)
    _save("sample", rows=rows, weights=weights, eligible=elig, actual=act, origin_idx=np.array(origin_idx),
          pattern=pattern, scale=scale, item_nbr=info.item_nbr.to_numpy(), store_nbr=info.store_nbr.to_numpy(),
          family=info.family.to_numpy().astype(str), item_abc=info.item_abc.to_numpy().astype(str))
    return panel, first_idx, origin_idx, rows, weights, elig, act


def run_simple(panel: Panel, rows: np.ndarray, origin_idx: list[int], weights: np.ndarray) -> None:
    models = {"naive": [], "ma4": [], "ma13": [], "seasonal_naive": [], "seasonal_aligned": [], "ma13_calendar": []}
    for o in origin_idx:
        yf = panel.y_filled
        sub = yf[rows]
        models["naive"].append(fm.naive(sub, o))
        models["ma4"].append(fm.moving_average(sub, o, 4))
        models["ma13"].append(fm.moving_average(sub, o, 13))
        sn = fm.seasonal_naive(sub, o)
        models["seasonal_naive"].append(sn)
        aligned = fm.aligned_seasonal_naive(sub, panel.calendar, o)
        models["seasonal_aligned"].append(np.where(np.isfinite(aligned), aligned, sn))
        chain = (np.nan_to_num(sub[:, : o + 1]) * weights[:, None]).sum(axis=0)
        effects = fm.calendar_effects(chain, panel.calendar, o)
        models["ma13_calendar"].append(fm.calendar_adjusted_average(sub, panel.calendar, effects, o))
    _save("simple", **{k: np.stack(v, axis=1).astype(np.float32) for k, v in models.items()})


def run_stats(panel: Panel, first_idx: np.ndarray, rows: np.ndarray, origin_idx: list[int], elig: np.ndarray) -> None:
    names = ["ses", "ets", "theta", "croston", "sba", "tsb", "adida", "imapa"]
    result = {n: np.full((len(rows), len(origin_idx), H), np.nan, dtype=np.float32) for n in names}
    seconds = {n: 0.0 for n in ["all"]}
    for k, o in enumerate(origin_idx):
        t0 = time.time()
        take = rows[elig[:, k]]
        out = fm.run_statsforecast(panel.y_filled, first_idx, panel.weeks, take, o, names)
        pos = np.flatnonzero(elig[:, k])
        for n in names:
            result[n][pos, k, :] = out[n]
        seconds["all"] += time.time() - t0
        print(f"stats origin {k + 1}/{len(origin_idx)} ({len(take):,} series) {time.time() - t0:.0f}s", flush=True)
    _save("stats", seconds=np.array([seconds["all"]]), **result)


def run_heavy_check(panel: Panel, first_idx: np.ndarray, rows: np.ndarray, origin_idx: list[int], elig: np.ndarray,
                    n_series: int = 300) -> None:
    """Time every statistical method on one core, and score ARIMA and seasonal Holt Winters on a small slice.

    Both of those are slow, and seasonal methods need two full years of history. The slice
    is the same series for every method, at the last two forecast dates.
    """
    rng = np.random.default_rng(SEED)
    ks = list(range(len(origin_idx) - 2, len(origin_idx)))
    common = np.flatnonzero(elig[:, ks].all(axis=1))
    pick = np.sort(rng.choice(common, size=min(n_series, len(common)), replace=False))
    names = ["ses", "croston", "tsb", "theta", "ets", "holt_winters", "arima"]
    out = {n: np.full((len(pick), len(ks), H), np.nan, dtype=np.float32) for n in names}
    seconds = {n: 0.0 for n in names}
    failed = []
    # a throwaway run so the one off cost of compiling the numerical code is not counted
    fm.run_statsforecast(panel.y_filled, first_idx, panel.weeks, rows[pick[:20]], origin_idx[ks[0]], ["ses", "ets", "theta", "croston"], n_jobs=1)
    for j, k in enumerate(ks):
        o = origin_idx[k]
        for n in names:
            t0 = time.time()
            try:
                res = fm.run_statsforecast(panel.y_filled, first_idx, panel.weeks, rows[pick], o, [n], n_jobs=1)
                out[n][:, j, :] = res[n]
            except Exception as exc:                         # a method that cannot run is a result too
                failed.append(f"{n}: {type(exc).__name__}")
                print(f"{n} failed at origin {k}: {type(exc).__name__}: {str(exc)[:80]}", flush=True)
            seconds[n] += time.time() - t0
        print(f"heavy check origin {j + 1}/{len(ks)} done", flush=True)
    per_1000 = {n: seconds[n] / (len(pick) * len(ks)) * 1000 for n in names}
    _save("heavy", pick=pick, ks=np.array(ks), names=np.array(names),
          seconds_per_1000_series=np.array([per_1000[n] for n in names]), failed=np.array(failed, dtype=object), **out)
    print({n: round(v, 1) for n, v in per_1000.items()}, flush=True)


def run_ml(panel: Panel, rows: np.ndarray, origin_idx: list[int], elig: np.ndarray, series_limit: int | None = None) -> None:
    """Global machine learning models, added in steps so the source of any gain can be seen.

    history      lagged sales, recent averages, last year's weeks, store and item descriptors
    calendar     plus paydays, holidays, events, Christmas and closure days
    promotion    plus the promotion plan, known two weeks ahead
    xgboost      the promotion variant again with a second library, as a cross check
    """
    if series_limit:
        rows, elig = rows[:series_limit], elig[:series_limit]
    horizons = list(range(1, H + 1))
    t0 = time.time()
    # Training uses a random half of the sample series. Every series gives many rows across
    # dates and horizons, so half is plenty, and the models are scored on all eligible series.
    train_rows = np.random.default_rng(SEED).choice(rows, size=min(TRAIN_SERIES, len(rows)), replace=False)
    train_all = fm.build_training_frame(panel, train_rows, max(origin_idx), step=4)
    num = train_all.select_dtypes("float64").columns
    train_all[num] = train_all[num].astype("float32")
    print(f"training table: {len(train_all):,} rows built in {time.time() - t0:.0f}s", flush=True)

    names = [f"lgbm_{v}" for v in fm.VARIANTS] + ["xgb_promotion"]
    result = {n: np.full((len(rows), len(origin_idx), H), np.nan, dtype=np.float32) for n in names}
    seconds = {n: 0.0 for n in names}
    importance = None
    for k, o in enumerate(origin_idx):
        train = train_all[train_all.target_week <= o]
        pos = np.flatnonzero(elig[:, k])
        take = rows[pos]
        ev = fm.make_features(panel, take, o, horizons)
        for name in names:
            variant = name.split("_", 1)[1]
            feats = fm.VARIANTS[variant]
            t1 = time.time()
            model = fm.fit_gbm(train, feats, "xgboost" if name.startswith("xgb") else "lightgbm")
            pred = fm.predict_gbm(model, ev, feats).reshape(len(horizons), len(take)).T
            seconds[name] += time.time() - t1
            result[name][pos, k, :] = pred
            if name == "lgbm_promotion" and k == len(origin_idx) - 1:
                importance = pd.DataFrame({"feature": feats, "gain": model.booster_.feature_importance("gain")})
        print(f"ml origin {k + 1}/{len(origin_idx)}: {len(train):,} training rows, {time.time() - t0:.0f}s so far", flush=True)
    suffix = "_test" if series_limit else ""
    _save(f"ml{suffix}", seconds=np.array([seconds[n] for n in names]), names=np.array(names), **result)
    if importance is not None:
        importance.sort_values("gain", ascending=False).to_csv(OUT / f"feature_importance{suffix}.csv", index=False)


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "simple"
    t0 = time.time()
    panel, first_idx, origin_idx, rows, weights, elig, act = setup()
    print(f"sample: {len(rows):,} series from {panel.series.iloc[rows].item_nbr.nunique()} items, "
          f"eligible per origin {elig.sum(axis=0).tolist()}", flush=True)
    if stage in ("simple", "all"):
        run_simple(panel, rows, origin_idx, weights)
    if stage in ("stats", "all"):
        run_stats(panel, first_idx, rows, origin_idx, elig)
    if stage in ("heavy", "all"):
        run_heavy_check(panel, first_idx, rows, origin_idx, elig)
    if stage in ("ml", "all"):
        run_ml(panel, rows, origin_idx, elig)
    if stage == "mltest":
        run_ml(panel, rows, origin_idx[-3:], elig[:, -3:], series_limit=4000)
    print(f"{stage} finished in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
