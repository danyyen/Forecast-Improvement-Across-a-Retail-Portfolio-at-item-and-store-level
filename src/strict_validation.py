"""Strictly chronological checks of three results that were first validated with some look ahead.

    python -m src.strict_validation

The main pipeline calibrates the planning ranges on the first five forecast dates and judges them on the last
three, picks the champion on all eight dates, and scores safety stock with a rule learned on the other seven dates.
Each of these lets some outcome that was not yet known when a test forecast was issued reach the rule. This module
repeats them under one rule: **a forecast issued on a date may only use outcomes that had already happened by that
date.** A forecast made on origin k for week h ahead has its outcome in week origin_k + h, so it counts only when
origin_k + h is at or before the date being tested.

Three checks, written to `outputs/validation/strict_checks.csv`:

1. Planning range coverage, store level and item level, on the last three dates, for the champion chosen in check 2.
2. The champion chosen only from outcomes known on the first judged date, scored on the last three dates.
3. Safety stock at a 95% target, learned only from earlier dates and completed windows, scored on dates 4 to 8.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config, intervals, metrics
from src import inventory_inputs as ii
from src.backtest_analysis import Results, champion_forecast, choose_champions, PATTERNS
from src.champions import CANDIDATES, JUDGE_ON, _item_bands
from src.forecast_data import load_panel
from src.safety_stock import SafetyTable, load_backtest, own_window, service_from, window_totals

OUT = config.ROOT / "outputs" / "validation" if hasattr(config, "ROOT") else config.PROCESSED.parent.parent / "outputs" / "validation"


def known_mask(origin_idx: np.ndarray, horizon: int, as_of: int) -> np.ndarray:
    """Origins by horizon weeks: True where the outcome of that forecast week had happened by week index `as_of`."""
    h = np.arange(1, horizon + 1)
    return (origin_idx[:, None] + h[None, :]) <= as_of


def interval_coverage(res: Results, champion: np.ndarray) -> pd.DataFrame:
    """Coverage of the planning range when each judged date is calibrated only on outcomes known on that date."""
    o = res.sample["origin_idx"]
    H = res.actual.shape[2]
    rows = []
    cov_store, cov_item = [], []
    res.item_level(["champion"])
    A, F, W = res.item_actual, res.item_forecast["champion"], res.item_weight
    band_item = _item_bands(A.shape)
    rel = (A - F) / np.maximum(F, 1.0)
    use_item = (F > 0) & (A > 0)
    for j in range(5, 8):
        known = known_mask(o, H, int(o[j]))
        known[j:, :] = False                                  # only earlier forecast dates
        # store level
        sel = res.scored & np.isfinite(champion) & known[None, :, :]
        resid = ((res.actual - champion) / res.scale)
        band = np.digitize(res.horizon, [5, 9])
        table = intervals.calibrate(resid[sel], res.weight[sel], res.pattern[sel], band[sel])
        low, high = intervals.apply_range(champion[:, j:j + 1, :], res.scale[:, j:j + 1, :], res.pattern[:, j:j + 1, :],
                                          band[:, j:j + 1, :], table)
        s = res.scored[:, j:j + 1, :] & np.isfinite(low)
        cov_store.append((float(metrics.coverage(res.actual[:, j:j + 1, :][s], low[s], high[s], res.weight[:, j:j + 1, :][s])), int(s.sum())))
        # item level
        tab = []
        for b in range(3):
            m = use_item & known[None, :, :] & (band_item == b)
            tab.append((intervals.weighted_quantile(rel[m], W[m], intervals.LOW_Q), intervals.weighted_quantile(rel[m], W[m], intervals.HIGH_Q)))
        tab = np.array(tab)
        lo = F[:, j, :] * (1 + tab[band_item[:, j, :], 0])
        hi = F[:, j, :] * (1 + tab[band_item[:, j, :], 1])
        s = (F[:, j, :] > 0) & (A[:, j, :] > 0)
        cov_item.append((float(metrics.coverage(A[:, j, :][s], lo[s], hi[s], W[:, j, :][s])), int(s.sum())))
    for name, c in (("store level", cov_store), ("item level, stores added up", cov_item)):
        n = np.array([x[1] for x in c], dtype=float)
        rows.append({"check": "planning range coverage, strict", "detail": name,
                     "value": float(np.average([x[0] for x in c], weights=n)), "note": "mean over the last 3 dates, champion and calibration both from known outcomes only"})
    return pd.DataFrame(rows)


def strict_mapping(res: Results) -> dict[str, str]:
    """The champion for each kind of demand, chosen only from outcomes known on the first judged date."""
    o = res.sample["origin_idx"]
    known = known_mask(o, res.actual.shape[2], int(o[5]))
    known[5:, :] = False
    pick = Results()
    pick.scored = pick.scored & known[None, :, :]
    return choose_champions(pick, CANDIDATES)


def champion_choice(res: Results, strict: dict[str, str]) -> pd.DataFrame:
    """Score the strictly chosen champion on the last three dates, next to the full sample choice."""
    full = choose_champions(res, CANDIDATES)
    rows = [{"check": "champion choice, strict", "detail": "method chosen on known outcomes only: " + ", ".join(f"{p} {m}" for p, m in strict.items()),
             "value": np.nan, "note": "full sample choice: " + ", ".join(f"{p} {m}" for p, m in full.items())}]
    judge = res.scored.copy()
    judge[:, :5, :] = False
    for label, mapping in (("strict choice", strict), ("full sample choice", full)):
        f = champion_forecast(res, mapping)
        m = judge & np.isfinite(f)
        rows.append({"check": "champion on the last 3 dates", "detail": f"{label}: WAPE", "value": metrics.wape(res.actual[m], f[m], res.weight[m]),
                     "note": f"bias {metrics.bias(res.actual[m], f[m], res.weight[m]):+.3f}"})
    bench = res.forecasts["ma13_calendar"]
    m = judge & np.isfinite(bench)
    rows.append({"check": "champion on the last 3 dates", "detail": "benchmark 13 week average with calendar: WAPE",
                 "value": metrics.wape(res.actual[m], bench[m], res.weight[m]), "note": f"bias {metrics.bias(res.actual[m], bench[m], res.weight[m]):+.3f}"})
    return pd.DataFrame(rows)


def safety_stock_forward() -> pd.DataFrame:
    """Safety stock at 95% learned only from earlier dates and windows that had finished, against the leave one out rule."""
    panel = load_panel(duckdb.connect())
    segments = pd.read_parquet(config.PROCESSED / "segments_item.parquet").reset_index()
    bt = load_backtest(panel, segments)
    totals = window_totals(bt)
    A, F = own_window(bt, totals)
    n = len(bt.origin_idx)
    p = np.full(len(bt.ids), 0.95)
    strict = np.zeros(A.shape)
    loo = np.zeros(A.shape)
    for k in range(n):
        # leave one out, as in the main pipeline
        t = SafetyTable(bt, totals, np.arange(n) != k)
        loo[:, k] = (t.factor_matrix(bt.xyz, bt.window, p, bt.promoted) * F)[:, k]
    first = 3
    for k in range(first, n):
        # forward only: earlier dates, and only windows whose last week had happened by date k
        masked = {}
        for W, (a, f) in totals.items():
            done = (bt.origin_idx + W) <= bt.origin_idx[k]
            done[k:] = False
            masked[W] = (a, np.where(done[None, :], f, 0.0))
        t = SafetyTable(bt, masked, np.ones(n, dtype=bool))
        strict[:, k] = (t.factor_matrix(bt.xyz, bt.window, p, bt.promoted) * F)[:, k]
    rows = []
    for label, ss in (("forward only", strict), ("leave one out (main pipeline)", loo)):
        use = np.zeros(A.shape, dtype=bool)
        use[:, first:] = True
        r = service_from(bt, A, F, ss, use)
        rows.append({"check": "safety stock at 95%, dates 4 to 8", "detail": label, "value": r["fill_rate"],
                     "note": f"cycle service {r['cycle_service']:.3f}, safety units {r['safety_units']:,.0f}, windows {r['windows']:,}"})
    return pd.DataFrame(rows)


def run(save: bool = True) -> pd.DataFrame:
    res = Results()
    strict = strict_mapping(res)
    champion = champion_forecast(res, strict)          # the ranges are checked on the champion chosen from known outcomes
    res.add("champion", champion)
    out = pd.concat([interval_coverage(res, champion), champion_choice(res, strict), safety_stock_forward()], ignore_index=True)
    if save:
        OUT.mkdir(parents=True, exist_ok=True)
        out.round(4).to_csv(OUT / "strict_checks.csv", index=False)
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 140)
    print(run().to_string(index=False))
