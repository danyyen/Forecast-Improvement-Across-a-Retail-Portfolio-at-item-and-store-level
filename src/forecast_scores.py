"""Two extra ways to score the forecast, for a reader who wants more than WAPE and lean.

    python -m src.forecast_scores

* Scaled error (MASE). Each miss is divided by how much that same series moved from one week to the next in the year
  before the forecast date. A score of 1.0 means the forecast missed by as much as a week to week move of that series.
  Below 1.0 is better. Unlike WAPE it gives a slow seller the same say as a big seller, so it checks the tail of the
  range that WAPE hides behind the big items.
* Range scores. The planning range is judged by how often it held (coverage) and also by how much sharpness it buys.
  Two common scores do that. The interval score adds the width of the range to a penalty for every outcome that lands
  outside it, so a range cannot win by being very wide. The quantile loss (pinball loss) scores the low and the high
  end as forecasts of the 10th and 90th percentile.

The ranges are set on the first five forecast dates and judged on the last three, as in `champions.py`. The champion
range is set beside a range built in the same way around the benchmark (the 13 week average with calendar adjustment),
so the question answered is whether a better forecast also gives a tighter range for the same coverage.

Writes `outputs/profile/forecast_scores_scaled.csv` and `forecast_scores_ranges.csv`.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config, intervals
from src.backtest_analysis import PATTERNS, Results, calibrate_ranges, champion_forecast, choose_champions, range_for
from src.champions import CALIBRATE_ON, CANDIDATES, JUDGE_ON, item_range_table, _item_bands
from src.forecast_data import load_panel

OUT = config.OUTPUTS / "profile"
ALPHA = 1.0 - (intervals.HIGH_Q - intervals.LOW_Q)       # 0.2: the range is aimed at 80% of outcomes
SCALE_WEEKS = 52                                          # the year of history before a forecast date that sets the scale
MIN_MOVES = 26                                            # fewer week to week moves than this and the series has no scale
METHODS = {"naive": "Repeat last week", "ma13_calendar": "Benchmark: 13 week average with calendar", "champion": "Champion: machine learning",
           "croston": "Croston, for slow sellers", "tsb": "TSB, for slow sellers"}


# ---- scaled error ----------------------------------------------------------------------------------------------
def naive_scale(y: np.ndarray, rows: np.ndarray, origin_idx: np.ndarray, weeks: int = SCALE_WEEKS, min_moves: int = MIN_MOVES) -> np.ndarray:
    """Average absolute week to week move of each series in the `weeks` before each forecast date. Series by dates.

    A series with fewer than `min_moves` usable moves, or that never moved, gets NaN and is left out of the score.
    """
    out = np.full((len(rows), len(origin_idx)), np.nan)
    for k, o in enumerate(origin_idx):
        seg = y[rows, max(o - weeks, 0): o + 1]
        move = np.abs(np.diff(seg, axis=1))
        ok = np.isfinite(move)
        n = ok.sum(axis=1)
        mean = np.where(n > 0, np.where(ok, move, 0.0).sum(axis=1) / np.maximum(n, 1), np.nan)
        out[:, k] = np.where((n >= min_moves) & (mean > 0), mean, np.nan)
    return out


def mase(actual: np.ndarray, forecast: np.ndarray, scale: np.ndarray, weight: np.ndarray, mask: np.ndarray) -> float:
    """Weighted average of the absolute miss divided by the series' own scale."""
    m = mask & np.isfinite(scale)
    err = np.abs(forecast[m] - actual[m]) / scale[m]
    return float(np.sum(weight[m] * err) / np.sum(weight[m])) if m.any() else float("nan")


# ---- range scores ----------------------------------------------------------------------------------------------
def interval_score(y: np.ndarray, low: np.ndarray, high: np.ndarray, alpha: float = ALPHA) -> np.ndarray:
    """Width of the range plus a penalty of 2 / alpha for every unit outside it. Lower is better."""
    return (high - low) + (2.0 / alpha) * np.maximum(low - y, 0.0) + (2.0 / alpha) * np.maximum(y - high, 0.0)


def pinball(y: np.ndarray, q_forecast: np.ndarray, q: float) -> np.ndarray:
    """Quantile loss. An outcome above the forecast costs q per unit, one below costs 1 - q."""
    d = y - q_forecast
    return np.maximum(q * d, (q - 1.0) * d)


def range_scores(y: np.ndarray, low: np.ndarray, high: np.ndarray, weight: np.ndarray) -> dict:
    """Coverage, relative width, relative interval score and relative quantile loss, all as a share of the units sold."""
    total = np.sum(weight * y)
    q_low, q_high = pinball(y, low, intervals.LOW_Q), pinball(y, high, intervals.HIGH_Q)
    return {"share_inside_range": float(np.sum(weight * ((y >= low) & (y <= high))) / np.sum(weight)),
            "range_width_pct_of_units": float(100 * np.sum(weight * (high - low)) / total),
            "interval_score_pct_of_units": float(100 * np.sum(weight * interval_score(y, low, high)) / total),
            "quantile_loss_10th_pct_of_units": float(100 * np.sum(weight * q_low) / total),
            "quantile_loss_90th_pct_of_units": float(100 * np.sum(weight * q_high) / total),
            "quantile_loss_average_pct_of_units": float(100 * np.sum(weight * (q_low + q_high) / 2) / total)}


def series_range_scores(res: Results, names: list[str]) -> pd.DataFrame:
    """One item in one store. Ranges set on the early dates, judged on the late ones, on the same cells for every method."""
    ranges = {}
    for n in names:
        early = calibrate_ranges(res, res.forecasts[n], CALIBRATE_ON)
        ranges[n] = range_for(res, res.forecasts[n], early, JUDGE_ON)
    mask = res.scored[:, JUDGE_ON, :].copy()
    for n in names:
        mask &= np.isfinite(ranges[n][0]) & np.isfinite(ranges[n][1])
    y, w = res.actual[:, JUDGE_ON, :][mask], res.weight[:, JUDGE_ON, :][mask]
    rows = [{"level": "One item in one store", "method": METHODS[n], **range_scores(y, ranges[n][0][mask], ranges[n][1][mask], w)} for n in names]
    return pd.DataFrame(rows)


def item_range_scores(res: Results, names: list[str]) -> pd.DataFrame:
    """One item with the stores added up, same set up."""
    res.item_level(names)
    A, W = res.item_actual, res.item_weight
    band = _item_bands(A.shape)
    use = A[:, JUDGE_ON, :] > 0
    ranges = {}
    for n in names:
        F = res.item_forecast[n]
        use &= F[:, JUDGE_ON, :] > 0
    for n in names:
        F = res.item_forecast[n]
        t = item_range_table(A, F, W, CALIBRATE_ON)
        lo = F[:, JUDGE_ON, :] * (1 + t.low.to_numpy()[band[:, JUDGE_ON, :]])
        hi = F[:, JUDGE_ON, :] * (1 + t.high.to_numpy()[band[:, JUDGE_ON, :]])
        ranges[n] = (lo, hi)
    y, w = A[:, JUDGE_ON, :][use], W[:, JUDGE_ON, :][use]
    rows = [{"level": "One item, stores added up", "method": METHODS[n], **range_scores(y, ranges[n][0][use], ranges[n][1][use], w)} for n in names]
    return pd.DataFrame(rows)


# ---- the run ---------------------------------------------------------------------------------------------------
def scaled_table(res: Results, scale: np.ndarray, names: list[str]) -> pd.DataFrame:
    m = res.mask_for(names)
    sc = np.broadcast_to(scale[:, :, None], res.actual.shape)
    rows = []
    for kind in ["all"] + PATTERNS:
        sel = m if kind == "all" else m & (res.pattern == kind)
        for n in names:
            rows.append({"kind_of_demand": kind, "method": METHODS[n], "scaled_error_mase": mase(res.actual, res.forecasts[n], sc, res.weight, sel),
                         "cells_scored": int((sel & np.isfinite(sc)).sum())})
    return pd.DataFrame(rows)


def build() -> dict:
    res = Results()
    mapping = choose_champions(res, CANDIDATES)
    res.add("champion", champion_forecast(res, mapping))
    names = ["naive", "ma13_calendar", "champion", "croston", "tsb"]
    panel = load_panel(duckdb.connect())
    scale = naive_scale(panel.y, res.sample["rows"], res.sample["origin_idx"])
    scaled = scaled_table(res, scale, names)
    ranges = pd.concat([series_range_scores(res, ["ma13_calendar", "champion"]), item_range_scores(res, ["ma13_calendar", "champion"])], ignore_index=True)
    return {"scaled": scaled, "ranges": ranges}


def main() -> None:
    pd.set_option("display.width", 220)
    out = build()
    OUT.mkdir(parents=True, exist_ok=True)
    out["scaled"].round(4).to_csv(OUT / "forecast_scores_scaled.csv", index=False)
    out["ranges"].round(4).to_csv(OUT / "forecast_scores_ranges.csv", index=False)
    print(out["scaled"].round(3).to_string(index=False))
    print(out["ranges"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
