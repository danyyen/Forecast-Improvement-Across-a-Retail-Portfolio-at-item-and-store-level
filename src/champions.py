"""Pick the champion method for each kind of demand and set the planning ranges.

    python -m src.champions

Reads the saved backtest, applies the rules in docs/decision_log.md (D21 and D27) and writes
    data/processed/backtest/champions.json         the method for each kind of demand
    data/processed/backtest/range_table.csv        planning range for one item in one store
    data/processed/backtest/item_range_table.csv   planning range for one item, stores added up
    data/processed/backtest/range_coverage.csv     how often the ranges held on dates they had not seen
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src import config, intervals, metrics
from src.backtest_analysis import Results, calibrate_ranges, champion_forecast, choose_champions, range_for

OUT = config.PROCESSED / "backtest"
CANDIDATES = ["ma13_calendar", "croston", "tsb", "lgbm_promotion"]
CALIBRATE_ON, JUDGE_ON = slice(0, 5), slice(5, 8)


def _item_bands(shape):
    return np.broadcast_to(np.digitize(np.arange(1, shape[2] + 1), [5, 9])[None, None, :], shape)


def item_range_table(A: np.ndarray, F: np.ndarray, W: np.ndarray, dates: slice) -> pd.DataFrame:
    """Low and high relative miss at item level, by stretch of the horizon."""
    band = _item_bands(A.shape)
    rel = (A - F) / np.maximum(F, 1.0)
    use = (F > 0) & (A > 0)
    rows = []
    for b in range(3):
        sel = use[:, dates, :] & (band[:, dates, :] == b)
        rows.append((b, intervals.weighted_quantile(rel[:, dates, :][sel], W[:, dates, :][sel], intervals.LOW_Q),
                     intervals.weighted_quantile(rel[:, dates, :][sel], W[:, dates, :][sel], intervals.HIGH_Q)))
    return pd.DataFrame(rows, columns=["band", "low", "high"])


def build(res: Results | None = None, save: bool = True) -> dict:
    res = res or Results()
    mapping = choose_champions(res, CANDIDATES)
    champion = champion_forecast(res, mapping)
    res.add("champion", champion)

    # Ranges for one item in one store: set on the first five dates, judged on the last three.
    early = calibrate_ranges(res, champion, CALIBRATE_ON)
    low, high = range_for(res, champion, early, JUDGE_ON)
    sel = res.scored[:, JUDGE_ON, :] & np.isfinite(low)
    rows = []
    for pat in ["steady", "variable", "occasional", "lumpy"]:
        m = sel & (res.pattern[:, JUDGE_ON, :] == pat)
        rows.append((pat, metrics.coverage(res.actual[:, JUDGE_ON, :][m], low[m], high[m], res.weight[:, JUDGE_ON, :][m])))
    rows.append(("all", metrics.coverage(res.actual[:, JUDGE_ON, :][sel], low[sel], high[sel], res.weight[:, JUDGE_ON, :][sel])))
    coverage = pd.DataFrame(rows, columns=["kind_of_demand", "share_inside_range"])

    # Ranges for one item, stores added up.
    res.item_level(["champion"])
    A, F, W = res.item_actual, res.item_forecast["champion"], res.item_weight
    early_item = item_range_table(A, F, W, CALIBRATE_ON)
    band = _item_bands(A.shape)
    late = (F[:, JUDGE_ON, :] > 0) & (A[:, JUDGE_ON, :] > 0)
    lo = F[:, JUDGE_ON, :] * (1 + early_item.low.to_numpy()[band[:, JUDGE_ON, :]])
    hi = F[:, JUDGE_ON, :] * (1 + early_item.high.to_numpy()[band[:, JUDGE_ON, :]])
    item_cov = metrics.coverage(A[:, JUDGE_ON, :][late], lo[late], hi[late], W[:, JUDGE_ON, :][late])
    coverage.loc[len(coverage)] = ["item level (stores added up)", item_cov]

    final_range = calibrate_ranges(res, champion, slice(0, 8))
    final_item = item_range_table(A, F, W, slice(0, 8))
    if save:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "champions.json").write_text(json.dumps(mapping, indent=2))
        final_range.round(4).to_csv(OUT / "range_table.csv", index=False)
        final_item.round(4).to_csv(OUT / "item_range_table.csv", index=False)
        coverage.round(4).to_csv(OUT / "range_coverage.csv", index=False)
    return {"mapping": mapping, "coverage": coverage, "range": final_range, "item_range": final_item}


def main() -> None:
    out = build()
    print("champions:", out["mapping"])
    print(out["coverage"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
