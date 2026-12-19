"""Phase 4, step 5b: the planner adjustment log, and how its value is scored.

The data holds no planner adjustments, so none are claimed here. This module defines the table a planning
tool would write each time a planner changes a statistical forecast, checks a log for mistakes, and scores
a log against what sold. The score is forecast value added for the last layer of the ladder, the planner:
did the adjusted forecast land closer to actual sales than the statistical one?

The score needs only the log and the actuals, so it runs the day real overrides exist.

    python -m src.adjustment_log          writes the empty template to outputs/planner/adjustment_log_template.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config

OUT = config.OUTPUTS / "planner"
REASON_CODES = ["promotion", "new_item", "supply", "market_news", "correction", "other"]
COLUMNS = {
    "adjustment_id": ("text", "A unique id for the change."),
    "logged_at": ("timestamp", "When the planner made the change."),
    "planner": ("text", "An id for the planner, so results can be read by person without names."),
    "item_nbr": ("integer", "The item changed."),
    "store_nbr": ("integer, optional", "The store. Leave empty when the change is at item level, across the account."),
    "week_start": ("date", "The Monday of the week changed."),
    "statistical_forecast": ("units", "The system forecast at the moment of the change."),
    "adjusted_forecast": ("units", "The forecast after the change."),
    "reason_code": ("text", "One of: " + ", ".join(REASON_CODES) + "."),
    "queue_rank": ("integer, optional", "The item's rank on the planner queue that week, if it came from the queue."),
    "note": ("text, optional", "What the planner knew that the model did not."),
}


def empty_log() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="object") for c in COLUMNS})


def validate(log: pd.DataFrame) -> list[str]:
    """Problems a reviewer should fix before scoring. An empty list means the log is usable."""
    problems = []
    missing = [c for c in COLUMNS if c not in log.columns]
    if missing:
        return [f"missing columns: {', '.join(missing)}"]
    if log.adjustment_id.duplicated().any():
        problems.append("adjustment_id is not unique")
    bad = ~log.reason_code.isin(REASON_CODES)
    if bad.any():
        problems.append(f"{int(bad.sum())} rows with an unknown reason_code")
    if (pd.to_numeric(log.statistical_forecast, errors="coerce") < 0).any() or (pd.to_numeric(log.adjusted_forecast, errors="coerce") < 0).any():
        problems.append("negative forecast")
    same = pd.to_numeric(log.adjusted_forecast, errors="coerce") == pd.to_numeric(log.statistical_forecast, errors="coerce")
    if same.any():
        problems.append(f"{int(same.sum())} rows where the adjusted forecast equals the statistical one")
    weeks = pd.to_datetime(log.week_start, errors="coerce")
    if weeks.isna().any() or (weeks.dt.dayofweek != 0).any():
        problems.append("week_start must be a Monday")
    if log.item_nbr.isna().any():
        problems.append("item_nbr is missing")
    return problems


def score_rows(log: pd.DataFrame, actuals: pd.DataFrame) -> pd.DataFrame:
    """Each override with the error before and after, against actual sales.

    `actuals` has item_nbr, week_start, actual and optionally store_nbr. A log row with no store is scored
    against the item's units added up over stores. Rows with no matching actual are dropped.
    """
    log = log.copy()
    log["week_start"] = pd.to_datetime(log.week_start)
    act = actuals.copy()
    act["week_start"] = pd.to_datetime(act.week_start)
    item_level = log[log.store_nbr.isna()].merge(
        act.groupby(["item_nbr", "week_start"], as_index=False).actual.sum(), on=["item_nbr", "week_start"], how="inner")
    store_level = log[log.store_nbr.notna()].merge(act, on=["item_nbr", "store_nbr", "week_start"], how="inner") \
        if "store_nbr" in act.columns else log.iloc[0:0].assign(actual=np.nan)
    rows = pd.concat([item_level, store_level], ignore_index=True)
    stat = pd.to_numeric(rows.statistical_forecast)
    adj = pd.to_numeric(rows.adjusted_forecast)
    rows["statistical_error"] = (stat - rows.actual).abs()
    rows["adjusted_error"] = (adj - rows.actual).abs()
    rows["error_removed"] = rows.statistical_error - rows.adjusted_error
    rows["moved_toward_actual"] = np.sign(adj - stat) == np.sign(rows.actual - stat)
    return rows


def summarise(rows: pd.DataFrame, by: str | None = "reason_code") -> pd.DataFrame:
    """Overrides, hit rate, error before and after, and the points of accuracy the planner added.

    Value added is the drop in WAPE across the overridden series weeks, in percentage points. A negative number
    means the overrides made the forecast worse.
    """
    def one(g: pd.DataFrame) -> pd.Series:
        total = g.actual.sum()
        before, after = g.statistical_error.sum() / total, g.adjusted_error.sum() / total
        return pd.Series({"overrides": len(g), "hit_rate_pct": 100 * g.moved_toward_actual.mean(),
                          "wape_before_pct": 100 * before, "wape_after_pct": 100 * after,
                          "value_added_points": 100 * (before - after), "units_of_error_removed": g.error_removed.sum(),
                          "share_made_worse_pct": 100 * (g.error_removed < 0).mean()})
    if rows.empty:
        return pd.DataFrame(columns=["overrides", "hit_rate_pct", "wape_before_pct", "wape_after_pct", "value_added_points",
                                     "units_of_error_removed", "share_made_worse_pct"])
    if by is None:
        return one(rows).to_frame().T.assign(group="all overrides")
    parts = []
    for key, g in rows.groupby(by):
        row = one(g)
        row["group"] = key
        parts.append(row)
    return pd.DataFrame(parts).reset_index(drop=True)


def write_template() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    empty_log().to_csv(OUT / "adjustment_log_template.csv", index=False)


def main() -> None:
    write_template()
    print(f"wrote {OUT / 'adjustment_log_template.csv'} with {len(COLUMNS)} columns")


if __name__ == "__main__":
    main()
