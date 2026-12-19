"""Phase 4, step 4: forecast value added.

Each layer of the forecast is a step up from the one before. Forecast value added is the accuracy a
layer gains over the previous one, so a planner can see which layers earn their running cost. The
ladder uses the Phase 3 backtest, so every number is on forecasts made without knowing the outcome.

    1. Repeat last week
    2. The 13 week average with a calendar adjustment (the benchmark)
    3. Machine learning on sales history
    4. Machine learning with the calendar
    5. Machine learning with the promotion plan (the champion)

The promotion plan is known two weeks ahead, so the last layer can only change weeks 1 and 2. The ladder
is therefore read separately for promoted and normal weeks in weeks 1 and 2, with weeks 3 to 12 and all
weeks beside them, and the promoted weeks are split by how often a shelf sells.

    python -m src.forecast_value

Writes plain CSV files to `outputs/promo/`.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config, metrics
from src import promo_uplift as pu
from src.backtest_analysis import Results
from src.forecast_data import load_panel

OUT = config.OUTPUTS / "promo"
LAYERS = [("naive", "Repeat last week"),
          ("ma13_calendar", "13 week average with calendar adjustment"),
          ("lgbm_history", "Machine learning on history"),
          ("lgbm_calendar", "Machine learning with calendar"),
          ("lgbm_promotion", "Machine learning with promotion plan")]
KEYS = [k for k, _ in LAYERS]
PLAN_WEEKS = 2                      # the promotion plan is known for weeks 1 and 2


def ladder(actual: np.ndarray, forecasts: dict[str, np.ndarray], weight: np.ndarray, mask: np.ndarray,
           layers: list[tuple[str, str]] = LAYERS) -> pd.DataFrame:
    """Error, accuracy and lean of each layer on the cells in `mask`, and the gain over the layer before.

    `gain_points` is the drop in WAPE in percentage points, so a positive number means the layer helped.
    """
    rows = []
    for key, name in layers:
        a, f, w = actual[mask], forecasts[key][mask], weight[mask]
        err = metrics.wape(a, f, w)
        rows.append({"layer": key, "layer_name": name, "series_weeks": int(mask.sum()),
                     "wape_pct": 100 * err, "accuracy_pct": 100 * metrics.accuracy(err),
                     "bias_pct": 100 * metrics.bias(a, f, w)})
    out = pd.DataFrame(rows)
    out["gain_points"] = -out.wape_pct.diff()
    return out


def promo_days_for_cells(promo_days: np.ndarray, rows: np.ndarray, origin_idx: np.ndarray, horizons: int) -> np.ndarray:
    """Promoted days in the target week of every backtest cell, series by origin by week ahead."""
    target = origin_idx[:, None] + 1 + np.arange(horizons)[None, :]
    return promo_days[rows][:, target]


def slice_masks(horizon: np.ndarray, promo: np.ndarray, band: np.ndarray) -> dict[str, np.ndarray]:
    """The cells each reading of the ladder looks at. `band` is one label per series."""
    known = np.isfinite(promo)
    promoted = known & (promo >= 1)
    heavy = known & (promo >= pu.HEAVY_MIN_DAYS)
    normal = known & (promo == 0)
    early, late = horizon <= PLAN_WEEKS, horizon > PLAN_WEEKS
    out = {
        "All weeks": np.ones(horizon.shape, dtype=bool),
        "Weeks 1 and 2, promoted": early & promoted,
        "Weeks 1 and 2, heavy promoted": early & heavy,
        "Weeks 1 and 2, light promoted": early & promoted & ~heavy,
        "Weeks 1 and 2, normal": early & normal,
        "Weeks 3 to 12, promoted": late & promoted,
        "Weeks 3 to 12, normal": late & normal,
    }
    for b in pu.BANDS[::-1]:
        out[f"Weeks 1 and 2, promoted, {b}"] = out["Weeks 1 and 2, promoted"] & (band[:, None, None] == b)
    return out


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    panel = load_panel(con)
    res = Results(parts=("simple", "ml"))
    s = res.sample
    promo = promo_days_for_cells(panel.promo_days, s["rows"], s["origin_idx"], res.actual.shape[2])
    _, finite = pu.eligibility(panel)
    band = pu.selling_band(pu.selling_share(panel, con, finite))[s["rows"]]

    scored = res.mask_for(KEYS)
    total_units = float(np.sum(res.weight[scored] * res.actual[scored]))
    tables = []
    for name, mask in slice_masks(res.horizon, promo, band).items():
        m = mask & scored
        if m.sum() == 0:
            continue
        t = ladder(res.actual, res.forecasts, res.weight, m)
        t.insert(0, "reading", name)
        t["share_of_units_pct"] = 100 * float(np.sum(res.weight[m] * res.actual[m])) / total_units
        tables.append(t)
    store = pd.concat(tables, ignore_index=True)

    item = res.item_level(KEYS).set_index("method")
    item_rows = pd.DataFrame([{"reading": "All weeks, one item across the account", "layer": k, "layer_name": n,
                               "wape_pct": 100 * item.loc[k, "wape"], "accuracy_pct": 100 * metrics.accuracy(item.loc[k, "wape"]),
                               "bias_pct": 100 * item.loc[k, "bias"]} for k, n in LAYERS])
    item_rows["gain_points"] = -item_rows.wape_pct.diff()
    result = pd.concat([store, item_rows], ignore_index=True)
    result.to_csv(OUT / "forecast_value_added.csv", index=False)
    return {"ladder": result}


def main() -> None:
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 20)
    out = run()["ladder"]
    show = out.pivot_table(index="reading", columns="layer", values="accuracy_pct", sort=False)[KEYS]
    print(show.round(1).to_string())
    gain = out.pivot_table(index="reading", columns="layer", values="gain_points", sort=False)[KEYS[1:]]
    print(gain.round(1).to_string())


if __name__ == "__main__":
    main()
