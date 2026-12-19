"""Planning ranges: how wrong has this kind of forecast been before?

A single number invites false confidence. The range here is built from the past
misses of the same method. For each kind of demand and each stretch of the horizon
(weeks 1 to 4, 5 to 8, 9 to 12) the misses are measured in units relative to the
series' recent level, and the 10th and 90th percentile of those misses set the low
and high end. About 8 outcomes in 10 should then land between low and high.

The calibration uses only forecasts made before the dates the range is judged on.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HORIZON_BANDS = [(1, 4), (5, 8), (9, 12)]
LOW_Q, HIGH_Q = 0.10, 0.90


def band_of(h: int) -> int:
    for k, (a, b) in enumerate(HORIZON_BANDS):
        if a <= h <= b:
            return k
    raise ValueError(h)


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    v, w = values[order], weights[order]
    cum = np.cumsum(w) - 0.5 * w
    cum /= w.sum()
    return float(np.interp(q, cum, v))


def calibrate(residual: np.ndarray, weight: np.ndarray, group: np.ndarray, band: np.ndarray) -> pd.DataFrame:
    """Low and high residual quantiles for every kind of demand and horizon band.

    `residual` is (actual minus forecast) divided by the series' recent level.
    """
    rows = []
    ok = np.isfinite(residual)
    for g in np.unique(group[ok]):
        for b in range(len(HORIZON_BANDS)):
            sel = ok & (group == g) & (band == b)
            if sel.sum() < 50:
                continue
            rows.append((g, b, weighted_quantile(residual[sel], weight[sel], LOW_Q),
                         weighted_quantile(residual[sel], weight[sel], HIGH_Q), int(sel.sum())))
    return pd.DataFrame(rows, columns=["group", "band", "low", "high", "n"])


def apply_range(forecast: np.ndarray, scale: np.ndarray, group: np.ndarray, band: np.ndarray,
                table: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Turn forecasts into low and high planning numbers using a calibration table."""
    low = np.full(forecast.shape, np.nan)
    high = np.full(forecast.shape, np.nan)
    for r in table.itertuples():
        sel = (group == r.group) & (band == r.band)
        low[sel] = np.maximum(0.0, forecast[sel] + r.low * scale[sel])
        high[sel] = forecast[sel] + r.high * scale[sel]
    return low, high
