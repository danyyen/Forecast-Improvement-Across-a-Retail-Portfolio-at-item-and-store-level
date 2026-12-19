"""The forecast for the next 12 weeks, from the last complete week of history.

The method for each series is the champion for its kind of demand, chosen by the
rolling backtest (see `reports/phase3_forecasting.md`). Every forecast comes with a
planning range built from how far past forecasts of the same kind were off.

    python -m src.forecast_next

Outputs
    data/processed/forecast_next12.parquet     one row per store, item and week
    outputs/forecast_item_next12.csv           one row per item and week, with a planning range
"""
from __future__ import annotations

import json
import time
import warnings

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import forecast_models as fm
from src import intervals
from src.backtest import eligible_at, first_observed, SEED
from src.forecast_data import Panel, load_panel
from src.forecast_promo_plan import promo_plan_matrix

H = fm.HORIZON
CHAMPIONS_FILE = config.PROCESSED / "backtest" / "champions.json"
RANGE_FILE = config.PROCESSED / "backtest" / "range_table.csv"
ITEM_RANGE_FILE = config.PROCESSED / "backtest" / "item_range_table.csv"
PRODUCTION_TRAIN_SERIES = 40000
FULL_FORECAST_MIN_WEEKS = 26
COLD_START_MIN_WEEKS = 4
COLD_START_MAX_WEEKS = 25


def _cold_start(panel: Panel, o: int, first_idx: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Series with under 26 weeks of history. A flat level from the weeks they have, flagged as low confidence."""
    y = panel.y
    sold = np.nan_to_num(y[:, o - 7: o + 1]).sum(axis=1) > 0
    age = o - first_idx + 1
    cold = sold & (age >= COLD_START_MIN_WEEKS) & (age <= COLD_START_MAX_WEEKS)
    rows_cold = rows[cold[rows]]
    level = np.array([np.nanmean(y[r, max(first_idx[r], o - 12): o + 1]) for r in rows_cold])
    return rows_cold, level


def fit_champion(panel: Panel, est: np.ndarray, o: int, name: str, t0: float | None = None):
    """Train a machine learning champion on the production sample of series. Returns the model and its inputs."""
    engine = "xgboost" if name.startswith("xgb") else "lightgbm"
    feats = fm.VARIANTS[name.split("_", 1)[1]]
    rng = np.random.default_rng(SEED)
    train_rows = rng.choice(est, size=min(PRODUCTION_TRAIN_SERIES, len(est)), replace=False)
    train = fm.build_training_frame(panel, train_rows, o, step=4)
    num = train.select_dtypes("float64").columns
    train[num] = train[num].astype("float32")
    print(f"{name}: training on {len(train):,} rows, {time.time() - (t0 or time.time()):.0f}s so far", flush=True)
    return fm.fit_gbm(train, feats, engine), feats


def build(champions: dict[str, str]) -> None:
    t0 = time.time()
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    panel = load_panel(con)
    first_idx = first_observed(panel)
    o = panel.y.shape[1] - 1
    print(f"history ends {panel.weeks[o].date()}, forecasting {H} weeks from {(panel.weeks[o] + pd.Timedelta(weeks=1)).date()}", flush=True)

    promo = promo_plan_matrix(panel, con)
    all_rows = np.arange(len(panel.series))
    est = all_rows[eligible_at(panel, all_rows, o, first_idx, min_history=FULL_FORECAST_MIN_WEEKS)]
    pattern = fm.pattern_at_origin(panel.y[est], o)
    scale = np.maximum(np.nan_to_num(fm._window_mean(panel.y_filled[est], o, 13), nan=0.25), 0.25)
    print(f"{len(est):,} series with a full forecast, patterns: {pd.Series(pattern).value_counts().to_dict()}", flush=True)

    forecasts = {}
    needed = sorted(set(champions.values()))
    if "ma13_calendar" in needed:
        chain = np.nan_to_num(panel.y_filled[est][:, : o + 1]).sum(axis=0)
        effects = fm.calendar_effects(chain, panel.calendar, o)
        forecasts["ma13_calendar"] = fm.calendar_adjusted_average(panel.y_filled[est], panel.calendar, effects, o)
    stat_needed = [m for m in needed if m in ("ses", "ets", "theta", "croston", "sba", "tsb", "adida", "imapa")]
    if stat_needed:
        out = fm.run_statsforecast(panel.y_filled, first_idx, panel.weeks, est, o, stat_needed)
        forecasts.update(out)
    ml_needed = [m for m in needed if m.startswith(("lgbm", "xgb"))]
    for name in ml_needed:
        model, feats = fit_champion(panel, est, o, name, t0)
        ev = fm.make_features(panel, est, o, list(range(1, H + 1)), promo_matrix=promo)
        forecasts[name] = fm.predict_gbm(model, ev, feats).reshape(H, len(est)).T

    chosen = np.full((len(est), H), np.nan)
    method = np.empty(len(est), dtype=object)
    for pat, name in champions.items():
        sel = pattern == pat
        chosen[sel] = forecasts[name][sel]
        method[sel] = name
    table = pd.read_csv(RANGE_FILE)
    band = np.broadcast_to(np.digitize(np.arange(1, H + 1), [5, 9])[None, :], chosen.shape)
    group = np.broadcast_to(pattern[:, None], chosen.shape)
    low, high = intervals.apply_range(chosen, np.broadcast_to(scale[:, None], chosen.shape), group, band, table)

    weeks = pd.date_range(panel.weeks[o] + pd.Timedelta(weeks=1), periods=H, freq="7D")
    full = _long(panel, est, weeks, chosen, low, high, method, pattern, "full")

    cold_rows, level = _cold_start(panel, o, first_idx, np.setdiff1d(all_rows, est))
    flat = np.repeat(level[:, None], H, axis=1)
    cold_band = np.broadcast_to(np.digitize(np.arange(1, H + 1), [5, 9])[None, :], flat.shape)
    c_low, c_high = intervals.apply_range(flat, np.broadcast_to(np.maximum(level, 0.25)[:, None], flat.shape),
                                          np.full(flat.shape, "lumpy"), cold_band, table[table.group == "lumpy"])
    cold = _long(panel, cold_rows, weeks, flat, c_low, c_high, np.full(len(cold_rows), "recent average"),
                 np.full(len(cold_rows), "new"), "low")
    result = pd.concat([full, cold], ignore_index=True)
    result.to_parquet(config.PROCESSED / "forecast_next12.parquet", index=False)
    print(f"{len(result):,} forecast rows for {result[['store_nbr', 'item_nbr']].drop_duplicates().shape[0]:,} series in {time.time() - t0:.0f}s", flush=True)
    _item_rollup(result)


def _long(panel: Panel, rows: np.ndarray, weeks: pd.DatetimeIndex, forecast, low, high, method, pattern, confidence) -> pd.DataFrame:
    info = panel.series.iloc[rows]
    n = len(rows)
    return pd.DataFrame({
        "store_nbr": np.repeat(info.store_nbr.to_numpy(), H).astype("int16"),
        "item_nbr": np.repeat(info.item_nbr.to_numpy(), H).astype("int32"),
        "week_start": np.tile(weeks.to_numpy(), n),
        "horizon": np.tile(np.arange(1, H + 1), n).astype("int8"),
        "forecast": forecast.reshape(-1).astype("float32"),
        "low": np.asarray(low).reshape(-1).astype("float32"),
        "high": np.asarray(high).reshape(-1).astype("float32"),
        "method": np.repeat(method, H),
        "pattern": np.repeat(pattern, H),
        "confidence": confidence,
    })


def _item_rollup(result: pd.DataFrame) -> None:
    """Add the stores up. Item ranges come from item level misses, because ranges for stores do not add."""
    items = pd.read_parquet(config.PROCESSED / "segments_item.parquet")[["item_nbr", "family", "abc", "treatment", "perishable"]]
    g = result.groupby(["item_nbr", "week_start", "horizon"], as_index=False).forecast.sum()
    table = pd.read_csv(ITEM_RANGE_FILE).set_index("band")
    band = np.digitize(g.horizon.to_numpy(), [5, 9])
    g["low"] = np.maximum(0.0, g.forecast * (1 + table.loc[band, "low"].to_numpy()))
    g["high"] = g.forecast * (1 + table.loc[band, "high"].to_numpy())
    g = g.merge(items, on="item_nbr", how="left")
    config.OUTPUTS.mkdir(parents=True, exist_ok=True)
    g.round(1).to_csv(config.OUTPUTS / "forecast_item_next12.csv", index=False)
    print(f"item forecast written: {g.item_nbr.nunique():,} items", flush=True)


def main() -> None:
    champions = json.loads(CHAMPIONS_FILE.read_text())
    print("champions:", champions, flush=True)
    build(champions)


if __name__ == "__main__":
    main()
