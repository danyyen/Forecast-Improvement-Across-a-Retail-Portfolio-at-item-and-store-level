"""How forecast accuracy is measured, in the terms a planner uses.

WAPE   The total miss in units as a share of the total units sold. A WAPE of 30%
       means that, summed over the items and weeks, the forecast was off by 30 units
       for every 100 sold. It is volume weighted, so big sellers count for more.
MAPE   Each week's miss as a share of that week's own sales, then averaged. Kept here
       only to show why it is not the headline measure (see docs/decision_log.md, D30).
Bias   Whether the forecast leans high or low. Positive means over forecasting,
       negative means under forecasting. A forecast can have a modest WAPE and still
       lean one way every week, which is how stockouts and overstock build up.
"""
from __future__ import annotations

import numpy as np


def wape(actual: np.ndarray, forecast: np.ndarray, weight: np.ndarray | None = None) -> float:
    ok = np.isfinite(actual) & np.isfinite(forecast)
    w = np.ones_like(actual, dtype=float) if weight is None else weight
    denom = np.sum(w[ok] * actual[ok])
    return float(np.sum(w[ok] * np.abs(forecast[ok] - actual[ok])) / denom) if denom > 0 else float("nan")


def bias(actual: np.ndarray, forecast: np.ndarray, weight: np.ndarray | None = None) -> float:
    ok = np.isfinite(actual) & np.isfinite(forecast)
    w = np.ones_like(actual, dtype=float) if weight is None else weight
    denom = np.sum(w[ok] * actual[ok])
    return float(np.sum(w[ok] * (forecast[ok] - actual[ok])) / denom) if denom > 0 else float("nan")


def mape(actual: np.ndarray, forecast: np.ndarray, weight: np.ndarray | None = None) -> float:
    """Average of each week's miss as a share of that week's sales.

    A week with zero sales has no percentage, so it is left out. That hides the weeks
    where an over forecast does the most harm.
    """
    ok = np.isfinite(actual) & np.isfinite(forecast) & (actual > 0)
    w = np.ones_like(actual, dtype=float) if weight is None else weight
    ape = np.abs(forecast[ok] - actual[ok]) / actual[ok]
    return float(np.sum(w[ok] * ape) / np.sum(w[ok])) if ok.any() else float("nan")


def accuracy(error: float) -> float:
    """Forecast accuracy as planners quote it: 100% minus the error, never below zero."""
    return max(0.0, 1.0 - error)


def coverage(actual: np.ndarray, low: np.ndarray, high: np.ndarray, weight: np.ndarray | None = None) -> float:
    """Share of outcomes that landed inside the planning range."""
    ok = np.isfinite(actual) & np.isfinite(low) & np.isfinite(high)
    w = np.ones_like(actual, dtype=float) if weight is None else weight
    inside = (actual[ok] >= low[ok]) & (actual[ok] <= high[ok])
    return float(np.sum(w[ok] * inside) / np.sum(w[ok]))
