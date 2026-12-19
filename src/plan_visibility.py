"""Phase 4, step 4b: what would a longer promotion calendar be worth?

The forecast knows the promotions agreed for the next two weeks and nothing beyond. In the backtest,
promoted weeks after week 2 hold about a third of the units and are forecast well below what sold. This
reruns the champion on the same series, forecast dates and training sample, with the plan known 4, 8 and 12
weeks ahead instead of 2. The two week run is repeated as a check, and must reproduce the stored forecasts.

The plan in the backtest is the promoted days that really happened, so each run assumes promotions go ahead
exactly as agreed. Real calendars change, so the gains are an upper bound.

    python -m src.plan_visibility          retrain and score, about 25 minutes
    python -m src.plan_visibility score    score the saved forecasts again

Writes `data/processed/backtest/plan_visibility.npz` and `outputs/promo/plan_visibility.csv`.
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

from src import backtest as bt
from src import config, metrics
from src import forecast_models as fm
from src.backtest_analysis import Results
from src.forecast_data import load_panel
from src.forecast_value import PLAN_WEEKS, promo_days_for_cells
from src import promo_uplift as pu

OUT = config.OUTPUTS / "promo"
FILE = config.PROCESSED / "backtest" / "plan_visibility.npz"
WEEKS_KNOWN = (2, 4, 8, 12)


def forecast_with_plan_known(panel, rows: np.ndarray, origin_idx: list[int], elig: np.ndarray, known_weeks: int) -> np.ndarray:
    """The champion's backtest forecasts with the promotion plan known `known_weeks` weeks ahead.

    Everything else follows `backtest.run_ml`: the same sample of series to train on, the same training
    dates, a model refit at every forecast date on rows that end before it.
    """
    horizons = list(range(1, bt.H + 1))
    feats = fm.VARIANTS["promotion"]
    previous = fm.PROMO_KNOWN_WEEKS
    fm.PROMO_KNOWN_WEEKS = known_weeks
    try:
        t0 = time.time()
        train_rows = np.random.default_rng(bt.SEED).choice(rows, size=min(bt.TRAIN_SERIES, len(rows)), replace=False)
        train_all = fm.build_training_frame(panel, train_rows, max(origin_idx), step=4)
        num = train_all.select_dtypes("float64").columns
        train_all[num] = train_all[num].astype("float32")
        print(f"plan known {known_weeks} weeks: training table {len(train_all):,} rows, {time.time() - t0:.0f}s", flush=True)
        out = np.full((len(rows), len(origin_idx), bt.H), np.nan, dtype=np.float32)
        for k, o in enumerate(origin_idx):
            train = train_all[train_all.target_week <= o]
            pos = np.flatnonzero(elig[:, k])
            ev = fm.make_features(panel, rows[pos], o, horizons)
            model = fm.fit_gbm(train, feats, "lightgbm")
            out[pos, k, :] = fm.predict_gbm(model, ev, feats).reshape(len(horizons), len(pos)).T
            print(f"plan known {known_weeks} weeks: origin {k + 1}/{len(origin_idx)}, {time.time() - t0:.0f}s", flush=True)
        return out
    finally:
        fm.PROMO_KNOWN_WEEKS = previous


def visibility_masks(horizon: np.ndarray, promo: np.ndarray) -> dict[str, np.ndarray]:
    """The cells each reading looks at. Promoted means at least one promoted day in the week being forecast."""
    known = np.isfinite(promo)
    promoted = known & (promo >= 1)
    normal = known & (promo == 0)
    heavy = known & (promo >= pu.HEAVY_MIN_DAYS)
    return {
        "All weeks": np.ones(horizon.shape, dtype=bool),
        "Weeks 1 and 2, promoted": (horizon <= PLAN_WEEKS) & promoted,
        "Weeks 3 to 12, promoted": (horizon > PLAN_WEEKS) & promoted,
        "Weeks 3 to 12, heavy promoted": (horizon > PLAN_WEEKS) & heavy,
        "Weeks 3 and 4, promoted": (horizon >= 3) & (horizon <= 4) & promoted,
        "Weeks 5 to 8, promoted": (horizon >= 5) & (horizon <= 8) & promoted,
        "Weeks 9 to 12, promoted": (horizon >= 9) & promoted,
        "Weeks 3 to 12, normal": (horizon > PLAN_WEEKS) & normal,
    }


def compare(actual: np.ndarray, weight: np.ndarray, forecasts: dict[int, np.ndarray], scored: np.ndarray,
            masks: dict[str, np.ndarray]) -> pd.DataFrame:
    """Error, accuracy and lean of each run on each reading, and the gain over the run with the shortest plan."""
    shortest = min(forecasts)
    total = float(np.sum(weight[scored] * actual[scored]))
    rows = []
    for name, mask in masks.items():
        m = mask & scored
        if not m.any():
            continue
        base = metrics.wape(actual[m], forecasts[shortest][m], weight[m])
        for k in sorted(forecasts):
            a, f, w = actual[m], forecasts[k][m], weight[m]
            err = metrics.wape(a, f, w)
            rows.append({"reading": name, "plan_known_weeks": k, "series_weeks": int(m.sum()),
                         "share_of_units_pct": 100 * float(np.sum(w * a)) / total,
                         "wape_pct": 100 * err, "accuracy_pct": 100 * metrics.accuracy(err),
                         "bias_pct": 100 * metrics.bias(a, f, w), "gain_points": 100 * (base - err)})
    return pd.DataFrame(rows)


def score(forecasts: dict[int, np.ndarray]) -> pd.DataFrame:
    import duckdb
    panel = load_panel(duckdb.connect())
    res = Results(parts=("simple", "ml"))
    s = res.sample
    promo = promo_days_for_cells(panel.promo_days, s["rows"], s["origin_idx"], res.actual.shape[2])
    scored = res.scored.copy()
    for f in forecasts.values():
        scored &= np.isfinite(f)
    table = compare(res.actual, res.weight, forecasts, scored, visibility_masks(res.horizon, promo))
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "plan_visibility.csv", index=False)
    return table


def main() -> None:
    import duckdb
    pd.set_option("display.width", 220)
    if len(sys.argv) > 1 and sys.argv[1] == "score":
        with np.load(FILE) as f:
            forecasts = {int(k.split("_")[1]): f[k] for k in f.files}
    else:
        panel = load_panel(duckdb.connect())
        with np.load(config.PROCESSED / "backtest" / "sample.npz", allow_pickle=True) as f:
            rows, origin_idx = f["rows"], [int(i) for i in f["origin_idx"]]
            elig = f["eligible"]
        forecasts = {k: forecast_with_plan_known(panel, rows, origin_idx, elig, k) for k in WEEKS_KNOWN}
        np.savez_compressed(FILE, **{f"known_{k}": v for k, v in forecasts.items()})
        with np.load(config.PROCESSED / "backtest" / "ml.npz", allow_pickle=True) as f:
            stored = f["lgbm_promotion"]
        both = np.isfinite(stored) & np.isfinite(forecasts[2])
        print(f"two week run against the stored backtest forecast: max difference {np.abs(stored[both] - forecasts[2][both]).max():.4f} units "
              f"over {both.sum():,} cells", flush=True)
    table = score(forecasts)
    pivot = table.pivot_table(index="reading", columns="plan_known_weeks", values="accuracy_pct", sort=False)
    print(pivot.round(1).to_string())
    print(table.pivot_table(index="reading", columns="plan_known_weeks", values="bias_pct", sort=False).round(1).to_string())


if __name__ == "__main__":
    main()
