"""Accuracy and bias for every item, using the champion methods.

The 650 item sample answers "which method is best". It cannot answer "which items are
consistently under forecast", because most items are not in it. This run takes the
champion for each kind of demand and backtests it on every eligible series at the same
eight forecast dates, then adds the stores up to item level.

    python -m src.backtest_full

Output: outputs/item_forecast_accuracy.csv, one row per item, ready for Power BI.
"""
from __future__ import annotations

import json
import time

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import forecast_models as fm
from src.backtest import ORIGINS, SEED, TRAIN_SERIES, eligible_at, first_observed
from src.forecast_data import load_panel, origin_index
from src.forecast_next import CHAMPIONS_FILE

H = fm.HORIZON
OUT = config.PROCESSED / "backtest"


def main() -> None:
    t0 = time.time()
    champions = json.loads(CHAMPIONS_FILE.read_text())
    needed = sorted(set(champions.values()))
    print("champions:", champions, flush=True)
    panel = load_panel(duckdb.connect())
    first_idx = first_observed(panel)
    origin_idx = [origin_index(panel, o) for o in ORIGINS]
    sample_rows = np.load(OUT / "sample.npz", allow_pickle=True)["rows"]
    train_rows = np.random.default_rng(SEED).choice(sample_rows, size=min(TRAIN_SERIES, len(sample_rows)), replace=False)
    all_rows = np.arange(len(panel.series))
    item_codes, item_ids = pd.factorize(panel.series.item_nbr.to_numpy())
    n_items, K = len(item_ids), len(origin_idx)
    item_actual = np.zeros((n_items, K, H))
    item_forecast = np.zeros((n_items, K, H))

    ml_train_all = None
    if any(m.startswith(("lgbm", "xgb")) for m in needed):
        ml_train_all = fm.build_training_frame(panel, train_rows, max(origin_idx), step=4)
        num = ml_train_all.select_dtypes("float64").columns
        ml_train_all[num] = ml_train_all[num].astype("float32")

    for k, o in enumerate(origin_idx):
        est = all_rows[eligible_at(panel, all_rows, o, first_idx)]
        pattern = fm.pattern_at_origin(panel.y[est], o)
        forecasts = {}
        if "ma13_calendar" in needed:
            chain = np.nan_to_num(panel.y_filled[est][:, : o + 1]).sum(axis=0)
            forecasts["ma13_calendar"] = fm.calendar_adjusted_average(
                panel.y_filled[est], panel.calendar, fm.calendar_effects(chain, panel.calendar, o), o)
        for m in [m for m in needed if m in ("ses", "ets", "theta", "croston", "sba", "tsb", "adida", "imapa")]:
            use = np.isin(pattern, [p for p, name in champions.items() if name == m])
            forecasts[m] = np.full((len(est), H), np.nan)
            if use.any():
                forecasts[m][use] = fm.run_statsforecast(panel.y_filled, first_idx, panel.weeks, est[use], o, [m])[m]
        for m in [m for m in needed if m.startswith(("lgbm", "xgb"))]:
            variant = m.split("_", 1)[1]
            feats = fm.VARIANTS[variant]
            train = ml_train_all[ml_train_all.target_week <= o]
            model = fm.fit_gbm(train, feats, "xgboost" if m.startswith("xgb") else "lightgbm")
            ev = fm.make_features(panel, est, o, list(range(1, H + 1)))
            forecasts[m] = fm.predict_gbm(model, ev, feats).reshape(H, len(est)).T
        chosen = np.full((len(est), H), np.nan)
        for pat, name in champions.items():
            sel = pattern == pat
            chosen[sel] = forecasts[name][sel]
        actual = panel.y[est, o + 1: o + 1 + H]
        ok = np.isfinite(actual) & np.isfinite(chosen)
        codes = item_codes[est]
        for h in range(H):
            sel = ok[:, h]
            item_actual[:, k, h] += np.bincount(codes[sel], weights=actual[sel, h], minlength=n_items)
            item_forecast[:, k, h] += np.bincount(codes[sel], weights=chosen[sel, h], minlength=n_items)
        print(f"origin {k + 1}/{K} done, {len(est):,} series, {time.time() - t0:.0f}s so far", flush=True)

    np.savez_compressed(OUT / "full_item_level.npz", item_ids=item_ids, actual=item_actual, forecast=item_forecast)
    _write_table(item_ids, item_actual, item_forecast)
    print(f"finished in {time.time() - t0:.0f}s", flush=True)


def _write_table(item_ids: np.ndarray, actual: np.ndarray, forecast: np.ndarray) -> None:
    a = actual.reshape(len(item_ids), -1)
    f = forecast.reshape(len(item_ids), -1)
    per_origin_a = actual.sum(axis=2)
    per_origin_f = forecast.sum(axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        origin_bias = (per_origin_f - per_origin_a) / per_origin_a
    table = pd.DataFrame({
        "item_nbr": item_ids,
        "units_scored": a.sum(axis=1),
        "wape": np.abs(f - a).sum(axis=1) / np.where(a.sum(axis=1) > 0, a.sum(axis=1), np.nan),
        "bias": (f.sum(axis=1) - a.sum(axis=1)) / np.where(a.sum(axis=1) > 0, a.sum(axis=1), np.nan),
        "forecast_dates_scored": (per_origin_a > 0).sum(axis=1),
        "dates_under_forecast": (origin_bias < -0.10).sum(axis=1),
        "dates_over_forecast": (origin_bias > 0.10).sum(axis=1),
    })
    items = pd.read_parquet(config.PROCESSED / "segments_item.parquet")[["item_nbr", "family", "abc", "treatment", "perishable"]]
    table = table.merge(items, on="item_nbr", how="left")
    table["lean"] = np.select(
        [(table.forecast_dates_scored >= 6) & (table.dates_under_forecast >= 6),
         (table.forecast_dates_scored >= 6) & (table.dates_over_forecast >= 6)],
        ["consistently low", "consistently high"], default="balanced")
    table = table[table.units_scored > 0]
    config.OUTPUTS.mkdir(parents=True, exist_ok=True)
    table.round(4).to_csv(config.OUTPUTS / "item_forecast_accuracy.csv", index=False)


if __name__ == "__main__":
    main()
