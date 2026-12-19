"""Turn the saved backtest forecasts into the accuracy tables a planner reads.

Everything is volume weighted and uses only forecasts that were really scored: the
series was eligible on the forecast date and the week was observed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config, intervals, metrics

OUT = config.PROCESSED / "backtest"
ORDER_BANDS = ["weeks 1 to 4", "weeks 5 to 8", "weeks 9 to 12"]


class Results:
    """The sample, the actuals, and every method's forecasts on the same footing."""

    def __init__(self, parts: tuple[str, ...] = ("simple", "stats", "ml")):
        with np.load(OUT / "sample.npz", allow_pickle=True) as f:
            self.sample = {k: f[k] for k in f.files}
        s = self.sample
        self.actual = s["actual"]
        self.weight = np.broadcast_to(s["weights"][:, None, None], self.actual.shape)
        self.eligible = np.broadcast_to(s["eligible"][:, :, None], self.actual.shape)
        self.scored = self.eligible & np.isfinite(self.actual)
        self.pattern = np.broadcast_to(s["pattern"][:, :, None], self.actual.shape)
        self.scale = np.broadcast_to(s["scale"][:, :, None], self.actual.shape)
        self.forecasts: dict[str, np.ndarray] = {}
        for part in parts:
            path = OUT / f"{part}.npz"
            if not path.exists():
                continue
            with np.load(path, allow_pickle=True) as f:
                for k in f.files:
                    if f[k].ndim == 3:
                        self.forecasts[k] = f[k]
        self.horizon = np.broadcast_to(np.arange(1, self.actual.shape[2] + 1)[None, None, :], self.actual.shape)
        self.timings: dict[str, float] = {}

    def add(self, name: str, forecast: np.ndarray) -> None:
        self.forecasts[name] = forecast

    # -- overall --------------------------------------------------------
    def mask_for(self, models: list[str]) -> np.ndarray:
        """Cells scored for every listed method, so the comparison is like for like."""
        m = self.scored.copy()
        for name in models:
            m &= np.isfinite(self.forecasts[name])
        return m

    def score(self, models: list[str], mask: np.ndarray | None = None) -> pd.DataFrame:
        m = self.mask_for(models) if mask is None else mask & self.mask_for(models)
        rows = []
        for name in models:
            a, f, w = self.actual[m], self.forecasts[name][m], self.weight[m]
            rows.append((name, metrics.wape(a, f, w), metrics.bias(a, f, w)))
        return pd.DataFrame(rows, columns=["method", "wape", "bias"]).sort_values("wape").reset_index(drop=True)

    def by_horizon_band(self, models: list[str]) -> pd.DataFrame:
        m = self.mask_for(models)
        rows = []
        for (lo, hi), label in zip(intervals.HORIZON_BANDS, ORDER_BANDS):
            sel = m & (self.horizon >= lo) & (self.horizon <= hi)
            for name in models:
                rows.append((label, name, metrics.wape(self.actual[sel], self.forecasts[name][sel], self.weight[sel])))
        return pd.DataFrame(rows, columns=["band", "method", "wape"])

    def by_horizon(self, models: list[str]) -> pd.DataFrame:
        m = self.mask_for(models)
        rows = []
        for h in range(1, self.actual.shape[2] + 1):
            sel = m & (self.horizon == h)
            for name in models:
                rows.append((h, name, metrics.wape(self.actual[sel], self.forecasts[name][sel], self.weight[sel])))
        return pd.DataFrame(rows, columns=["horizon", "method", "wape"])

    def by_pattern(self, models: list[str]) -> pd.DataFrame:
        m = self.mask_for(models)
        rows = []
        for pat in ["steady", "variable", "occasional", "lumpy"]:
            sel = m & (self.pattern == pat)
            share = float(np.sum(self.weight[sel] * self.actual[sel]) / np.sum(self.weight[m] * self.actual[m]))
            for name in models:
                rows.append((pat, name, metrics.wape(self.actual[sel], self.forecasts[name][sel], self.weight[sel]),
                             metrics.bias(self.actual[sel], self.forecasts[name][sel], self.weight[sel]), share))
        return pd.DataFrame(rows, columns=["pattern", "method", "wape", "bias", "share_of_units"])

    # -- level of aggregation ------------------------------------------
    def item_level(self, models: list[str]) -> pd.DataFrame:
        """Accuracy when the stores of an item are added up, which is the level a manufacturer plans at."""
        m = self.mask_for(models)
        item = self.sample["item_nbr"]
        codes, uniq = pd.factorize(item)
        n_items = len(uniq)
        K, H = self.actual.shape[1], self.actual.shape[2]
        item_w = pd.Series(self.sample["weights"]).groupby(codes).first().to_numpy()
        act = np.zeros((n_items, K, H))
        fc = {n: np.zeros((n_items, K, H)) for n in models}
        for k in range(K):
            for h in range(H):
                ok = m[:, k, h]
                act[:, k, h] = np.bincount(codes[ok], weights=self.actual[ok, k, h], minlength=n_items)
                for n in models:
                    fc[n][:, k, h] = np.bincount(codes[ok], weights=self.forecasts[n][ok, k, h], minlength=n_items)
        W = np.broadcast_to(item_w[:, None, None], act.shape)
        self.item_actual, self.item_forecast, self.item_weight, self.item_index = act, fc, W, uniq
        rows = [(n, metrics.wape(act[act > 0], fc[n][act > 0], W[act > 0]), metrics.bias(act[act > 0], fc[n][act > 0], W[act > 0]))
                for n in models]
        return pd.DataFrame(rows, columns=["method", "wape", "bias"]).sort_values("wape")

    def by_week_type(self, models: list[str], calendar: pd.DataFrame) -> pd.DataFrame:
        m = self.mask_for(models)
        o = self.sample["origin_idx"]
        t = o[:, None] + 1 + np.arange(self.actual.shape[2])[None, :]
        xmas = calendar.christmas_week.to_numpy()[t] > 0
        holds = calendar.holds_first.to_numpy()[t]
        kind = np.where(xmas, "Christmas week", np.where(holds, "Week with the 1st", "Other weeks"))
        K = np.broadcast_to(kind[None, :, :], self.actual.shape)
        rows = []
        for label in ["Week with the 1st", "Christmas week", "Other weeks"]:
            sel = m & (K == label)
            for name in models:
                rows.append((label, name, metrics.wape(self.actual[sel], self.forecasts[name][sel], self.weight[sel])))
        return pd.DataFrame(rows, columns=["week_type", "method", "wape"])


# -- champions and planning ranges ----------------------------------------
PATTERNS = ["steady", "variable", "occasional", "lumpy"]


COMPLEXITY = ["naive", "ma4", "ma13", "ma13_calendar", "seasonal_naive", "ses", "croston", "sba", "tsb", "adida", "imapa",
              "theta", "ets", "lgbm_history", "lgbm_calendar", "lgbm_promotion", "xgb_promotion"]


def choose_champions(res: Results, candidates: list[str], max_abs_bias: float = 0.05, tolerance: float = 0.01) -> dict[str, str]:
    """For each kind of demand, the simplest method that is within a point of the most accurate.

    Two guards. A method that leans 5% or more in one direction does not qualify, because
    it would build stock or stockouts. And a complicated method has to beat a simpler one
    by more than a point (tolerance 0.01) to be chosen, because complexity has a running cost.
    """
    mask = res.mask_for(candidates)
    chosen = {}
    for pat in PATTERNS:
        sel = mask & (res.pattern == pat)
        if not sel.any():
            continue                                  # a kind of demand with no scored cases takes the fallback below
        table = []
        for m in candidates:
            a, f, w = res.actual[sel], res.forecasts[m][sel], res.weight[sel]
            table.append((m, metrics.wape(a, f, w), metrics.bias(a, f, w)))
        df = pd.DataFrame(table, columns=["method", "wape", "bias"])
        ok = df[df.bias.abs() <= max_abs_bias]
        pool = ok if len(ok) else df
        near = pool[pool.wape <= pool.wape.min() + tolerance]
        near = near.assign(rank=near.method.map({m: i for i, m in enumerate(COMPLEXITY)}).fillna(99))
        chosen[pat] = near.sort_values("rank").iloc[0].method
    fallback = chosen.get("steady", next(iter(chosen.values())))
    return {pat: chosen.get(pat, fallback) for pat in PATTERNS}


def champion_forecast(res: Results, mapping: dict[str, str]) -> np.ndarray:
    """Each series gets the champion for the kind of demand it showed on that forecast date."""
    out = np.full(res.actual.shape, np.nan, dtype=np.float32)
    for pat, method in mapping.items():
        sel = res.pattern == pat
        out[sel] = res.forecasts[method][sel]
    return out


def calibrate_ranges(res: Results, forecast: np.ndarray, origins: slice) -> pd.DataFrame:
    """Planning range table from the misses on the chosen forecast dates."""
    resid = ((res.actual - forecast) / res.scale)[:, origins, :]
    sel = res.scored[:, origins, :] & np.isfinite(forecast[:, origins, :])
    band = np.digitize(res.horizon[:, origins, :], [5, 9]) 
    return intervals.calibrate(resid[sel], res.weight[:, origins, :][sel], res.pattern[:, origins, :][sel], band[sel])


def range_for(res: Results, forecast: np.ndarray, table: pd.DataFrame, origins: slice) -> tuple[np.ndarray, np.ndarray]:
    band = np.digitize(res.horizon[:, origins, :], [5, 9])
    low, high = intervals.apply_range(forecast[:, origins, :], res.scale[:, origins, :], res.pattern[:, origins, :], band, table)
    return low, high
