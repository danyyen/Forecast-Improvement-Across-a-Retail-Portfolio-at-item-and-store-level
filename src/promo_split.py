"""Phase 4, step 3: split the next two weeks of the forecast into baseline and promotion effect.

The production forecast knows the promotions agreed with the account for the next two weeks.
The champion is run twice for those weeks with everything else the same. Once with the plan, which
reproduces the production forecast. Once with the plan removed, so no day is promoted, which is
the baseline. The difference is the promotion effect, and baseline plus promotion effect adds up to
the forecast exactly.

The model's baseline can already carry some lift, because it learned from promoted weeks. So the
split is checked against the shelf regression of `promo_uplift`: for each promoted series week on a
daily seller, is the lift the model implies within a factor of two of what the regression finds?
Series outside that range go on a short list for a planner. Slower shelves are compared in the check
table and not flagged, because their regression lift also reflects whether the shelf was stocked.

A third view sits beside the other two: each series' own normal level, the average of its last 26
weeks without a promoted day. A promotion that is already running at the forecast date leaves its
mark on the recent sales the model reads, so the normal level shows whether that inflates the baseline.

Weeks 3 to 12 have no known promotion, so they are not split.

    python -m src.promo_split

Writes `data/processed/forecast_promotion_split.parquet` and plain CSV files to `outputs/promo/`.
"""
from __future__ import annotations

import time

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import forecast_models as fm
from src import promo_uplift as pu
from src.backtest import eligible_at, first_observed
from src.forecast_data import Panel, load_panel
from src.forecast_next import FULL_FORECAST_MIN_WEEKS, fit_champion
from src.forecast_promo_plan import promo_plan_matrix

OUT = config.OUTPUTS / "promo"
CHAMPION = "lgbm_promotion"
WEEKS = fm.PROMO_KNOWN_WEEKS
TOLERANCE = 2.0                     # model lift within half to double the regression lift counts as agreeing
NORMAL_WEEKS = 26                   # the normal level looks back this far
MIN_NORMAL_WEEKS = 6                # and needs this many weeks without a promoted day


def promo_class(days: np.ndarray) -> np.ndarray:
    """None, light (1 to 3 promoted days) or heavy (4 to 7), the same classes as the uplift."""
    return np.select([days >= pu.HEAVY_MIN_DAYS, days >= 1], ["heavy", "light"], "none")


def split_forecast(panel: Panel, est: np.ndarray, o: int, model, feats: list[str], promo: np.ndarray) -> pd.DataFrame:
    """Forecast with the plan and with the plan removed, for each week the plan covers.

    `est` are the series with a full forecast. `promo` is the plan matrix: history followed by future weeks.
    """
    n_hist = panel.promo_days.shape[1]
    horizons = list(range(1, WEEKS + 1))

    def forecast(matrix: np.ndarray) -> np.ndarray:
        frame = fm.make_features(panel, est, o, horizons, promo_matrix=matrix)
        return fm.predict_gbm(model, frame, feats).reshape(WEEKS, len(est)).T

    planned = forecast(promo)
    removed = promo.copy()
    removed[:, n_hist: n_hist + WEEKS] = 0.0
    baseline = forecast(removed)
    days = promo[est][:, n_hist: n_hist + WEEKS]
    weeks = pd.date_range(panel.weeks[o] + pd.Timedelta(weeks=1), periods=WEEKS, freq="7D")
    info = panel.series.iloc[est]
    out = pd.DataFrame({
        "row": np.repeat(est, WEEKS),
        "store_nbr": np.repeat(info.store_nbr.to_numpy(), WEEKS),
        "item_nbr": np.repeat(info.item_nbr.to_numpy(), WEEKS),
        "week_start": np.tile(weeks.to_numpy(), len(est)),
        "horizon": np.tile(np.arange(1, WEEKS + 1), len(est)),
        "promo_days": days.reshape(-1),
        "forecast": planned.reshape(-1),
        "baseline": baseline.reshape(-1),
    })
    out["promo_class"] = promo_class(out.promo_days.to_numpy())
    out["promotion_effect"] = out.forecast - out.baseline
    return out


def reconcile(split: pd.DataFrame, stored: pd.DataFrame) -> dict:
    """The run with the plan against the production forecast, for the weeks both cover."""
    key = ["store_nbr", "item_nbr", "week_start"]
    got = split[key + ["forecast"]].merge(stored[key + ["forecast"]], on=key, suffixes=("", "_stored"))
    diff = (got.forecast - got.forecast_stored).abs()
    return {"series_weeks": len(got), "max_abs_diff_units": float(diff.max()),
            "share_within_0_01": float((diff <= 0.01).mean()),
            "total_diff_pct": float(100 * (got.forecast.sum() / got.forecast_stored.sum() - 1))}


def normal_level(panel: Panel) -> np.ndarray:
    """Average weekly units over the last 26 weeks with no promoted day, for series with at least 6 such weeks."""
    y, promo = panel.y[:, -NORMAL_WEEKS:], panel.promo_days[:, -NORMAL_WEEKS:]
    normal = np.isfinite(y) & np.isfinite(promo) & (promo == 0)
    n = normal.sum(axis=1)
    total = np.where(normal, y, 0.0).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n >= MIN_NORMAL_WEEKS, total / n, np.nan)


def implied_lift_pct(forecast: np.ndarray, baseline: np.ndarray) -> np.ndarray:
    """Lift on the log of one plus units, the scale the regression is fitted on."""
    return 100 * (np.exp(np.log1p(np.maximum(forecast, 0)) - np.log1p(np.maximum(baseline, 0))) - 1)


def reference_lifts() -> dict[tuple[str, str], float]:
    """Regression lift for a light or heavy week, by selling frequency band."""
    path = OUT / "uplift_by_group.csv"
    if not path.exists():
        pu.run()
    e = pd.read_csv(path)
    e = e[(e.kind_of_group == "selling frequency") & e.effect.isin(["light", "heavy"])]
    return {(g, eff): float(v) for g, eff, v in zip(e.group, e.effect, e.uplift_pct)}


def check_against_regression(split: pd.DataFrame, band: np.ndarray, in_sample: np.ndarray,
                             reference: dict[tuple[str, str], float], level: np.ndarray | None = None,
                             running: np.ndarray | None = None) -> pd.DataFrame:
    """Add the implied lift, the regression lift for the same kind of shelf, and whether they agree.

    `level` is each series' normal level and `running` says whether it was already promoted in the last
    week of history. Both are optional and add the third view.
    """
    out = split.copy()
    rows = out.row.to_numpy()
    out["band"] = band[rows]
    out["normal_level"] = level[rows] if level is not None else np.nan
    out["lift_vs_normal_pct"] = implied_lift_pct(out.forecast.to_numpy(), out.normal_level.to_numpy())
    out["status"] = np.where(running[rows], "already on promotion", "new to promotion") if running is not None else "unknown"
    out["compared"] = (out.promo_class != "none").to_numpy() & in_sample[out.row.to_numpy()]
    clean = out.compared & (out.band == pu.CLEAN_BAND)
    out["implied_lift_pct"] = implied_lift_pct(out.forecast.to_numpy(), out.baseline.to_numpy())
    out["regression_lift_pct"] = [reference.get((b, c), np.nan) for b, c in zip(out.band, out.promo_class)]
    out["expected_units"] = (1 + out.baseline) * (1 + out.regression_lift_pct / 100) - 1
    ratio = out.implied_lift_pct / out.regression_lift_pct
    out["lift_check"] = np.select([~clean, ratio < 1 / TOLERANCE, ratio > TOLERANCE],
                                  ["not checked", "below", "above"], "inside")
    return out


def check_table(checked: pd.DataFrame) -> pd.DataFrame:
    """Model lift against regression lift, for each selling band and promotion class."""
    rows = []
    for (band, cls), g in checked[checked.compared].groupby(["band", "promo_class"]):
        flagged = band == pu.CLEAN_BAND
        rows.append({
            "band": band, "promotion": cls, "series_weeks": len(g),
            "model_median_lift_pct": g.implied_lift_pct.median(),
            "model_average_lift_pct": 100 * (np.exp(np.log1p(g.implied_lift_pct / 100).mean()) - 1),
            "model_volume_lift_pct": 100 * (g.forecast.sum() / g.baseline.sum() - 1),
            "normal_level_median_lift_pct": g.lift_vs_normal_pct.median(),
            "normal_level_series_weeks": int(g.lift_vs_normal_pct.notna().sum()),
            "regression_lift_pct": g.regression_lift_pct.iloc[0],
            "share_inside_pct": 100 * (g.lift_check == "inside").mean() if flagged else np.nan,
            "share_below_pct": 100 * (g.lift_check == "below").mean() if flagged else np.nan,
            "share_above_pct": 100 * (g.lift_check == "above").mean() if flagged else np.nan,
        })
    return pd.DataFrame(rows)


def status_table(checked: pd.DataFrame) -> pd.DataFrame:
    """The three views again, split by whether the promotion was already running at the forecast date."""
    rows = []
    for (band, cls, status), g in checked[checked.compared].groupby(["band", "promo_class", "status"]):
        rows.append({"band": band, "promotion": cls, "status": status, "series_weeks": len(g),
                     "model_median_lift_pct": g.implied_lift_pct.median(),
                     "normal_level_median_lift_pct": g.lift_vs_normal_pct.median(),
                     "regression_lift_pct": g.regression_lift_pct.iloc[0]})
    return pd.DataFrame(rows)


def check_list(checked: pd.DataFrame) -> pd.DataFrame:
    """Daily seller series weeks whose model lift is outside the range, largest unit gap first.

    `gap_units` is the forecast minus what the regression lift would give on the same baseline.
    Positive means the forecast is higher than a typical promotion would produce.
    """
    out = checked[checked.lift_check.isin(["below", "above"])].copy()
    out["gap_units"] = out.forecast - out.expected_units
    out = out.reindex(out.gap_units.abs().sort_values(ascending=False).index)
    cols = ["store_nbr", "item_nbr", "week_start", "promo_class", "promo_days", "baseline", "forecast",
            "implied_lift_pct", "regression_lift_pct", "lift_check", "gap_units"]
    return out[cols].round(1).reset_index(drop=True)


def weekly_summary(split: pd.DataFrame, stored: pd.DataFrame) -> pd.DataFrame:
    """Units by week, and how much of the production forecast the split covers."""
    full = split.groupby("week_start").agg(
        series_split=("row", "size"),
        series_light=("promo_class", lambda c: int((c == "light").sum())),
        series_heavy=("promo_class", lambda c: int((c == "heavy").sum())),
        forecast=("forecast", "sum"), baseline=("baseline", "sum"), promotion_effect=("promotion_effect", "sum"),
        series_with_negative_effect=("promotion_effect", lambda e: int((e < -0.01).sum())))
    total = stored[stored.horizon <= WEEKS].groupby("week_start").forecast.sum().rename("production_forecast_all_series")
    out = full.join(total).reset_index()
    out["split_share_of_forecast_pct"] = 100 * out.forecast / out.production_forecast_all_series
    out["promotion_share_of_forecast_pct"] = 100 * out.promotion_effect / out.forecast
    return out


def item_rollup(split: pd.DataFrame) -> pd.DataFrame:
    items = pd.read_parquet(config.PROCESSED / "segments_item.parquet")[["item_nbr", "family"]]
    g = split.groupby(["item_nbr", "week_start"]).agg(
        forecast=("forecast", "sum"), baseline=("baseline", "sum"), promotion_effect=("promotion_effect", "sum"),
        stores_light=("promo_class", lambda c: int((c == "light").sum())),
        stores_heavy=("promo_class", lambda c: int((c == "heavy").sum()))).reset_index()
    g = g.merge(items, on="item_nbr", how="left")
    g["family"] = g.family.map(pu.tidy_category)
    return g.round(1)


def run() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    panel = load_panel(con)
    first_idx = first_observed(panel)
    o = panel.y.shape[1] - 1
    promo = promo_plan_matrix(panel, con)
    rows = np.arange(len(panel.series))
    est = rows[eligible_at(panel, rows, o, first_idx, min_history=FULL_FORECAST_MIN_WEEKS)]
    model, feats = fit_champion(panel, est, o, CHAMPION, t0)
    split = split_forecast(panel, est, o, model, feats, promo)
    print(f"split {len(est):,} series for {WEEKS} weeks, {time.time() - t0:.0f}s", flush=True)

    stored = pd.read_parquet(config.PROCESSED / "forecast_next12.parquet")
    stored["week_start"] = pd.to_datetime(stored.week_start)
    rec = reconcile(split, stored)
    print("reconciliation with the production forecast:", rec, flush=True)

    keep, finite = pu.eligibility(panel)
    share = pu.selling_share(panel, con, finite)
    band = pu.selling_band(share)
    running = np.nan_to_num(panel.promo_days[:, -1], nan=0.0) > 0
    checked = check_against_regression(split, band, keep, reference_lifts(), normal_level(panel), running)

    check = check_table(checked)
    by_status = status_table(checked)
    summary = weekly_summary(split, stored)
    items = item_rollup(split)
    listing = check_list(checked)
    flat = checked.drop(columns=["row"])
    flat.to_parquet(config.PROCESSED / "forecast_promotion_split.parquet", index=False)
    check.to_csv(OUT / "forecast_split_check.csv", index=False)
    by_status.to_csv(OUT / "forecast_split_check_by_status.csv", index=False)
    summary.to_csv(OUT / "forecast_split_weekly.csv", index=False)
    items.to_csv(OUT / "forecast_promotion_split_item.csv", index=False)
    listing.to_csv(OUT / "forecast_promotion_check_list.csv", index=False)
    pd.DataFrame([rec]).to_csv(OUT / "forecast_split_reconciliation.csv", index=False)
    print(f"written, {time.time() - t0:.0f}s", flush=True)
    return {"split": flat, "check": check, "summary": summary, "items": items, "list": listing, "by_status": by_status, "reconciliation": rec}


def main() -> None:
    out = run()
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    print(out["summary"].round(1).to_string(index=False))
    print(out["check"].round(1).to_string(index=False))
    print(f"{len(out['list']):,} daily seller series weeks on the check list")


if __name__ == "__main__":
    main()
