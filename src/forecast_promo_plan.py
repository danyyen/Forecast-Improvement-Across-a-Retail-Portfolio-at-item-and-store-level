"""The promotion plan that is known on the forecast date.

The competition's test file lists the promotion flag for every store and item for 16
days after the last day of history. That is what a planner would have from the
account: the promotions already agreed for the next two weeks. Beyond that the plan
is unknown, and the models are told so (the value is left empty, never assumed zero).
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config
from src.forecast_data import Panel, FUTURE_WEEKS


def promo_plan_matrix(panel: Panel, con: duckdb.DuckDBPyConnection | None = None) -> np.ndarray:
    """Promoted days per series for the weeks after the history, empty where the plan is not known.

    The result has the history columns of `panel.promo_days` followed by FUTURE_WEEKS
    columns, with only the first two future weeks filled.
    """
    con = con or duckdb.connect()
    interim = config.INTERIM.as_posix()
    first_future = panel.weeks[-1] + pd.Timedelta(weeks=1)
    flags = con.execute(f"""
        WITH d AS (
            SELECT store_nbr, item_nbr, date, onpromotion FROM read_parquet('{interim}/train.parquet')
            WHERE date >= DATE '{first_future:%Y-%m-%d}'
            UNION ALL
            SELECT store_nbr, item_nbr, date, onpromotion FROM read_parquet('{interim}/test.parquet')
        )
        SELECT store_nbr, item_nbr, date_trunc('week', date)::DATE AS week_start,
               SUM(CASE WHEN onpromotion THEN 1 ELSE 0 END) AS promo_days
        FROM d GROUP BY ALL
    """).df()
    flags["week_start"] = pd.to_datetime(flags.week_start)
    n_hist = panel.promo_days.shape[1]
    out = np.full((panel.promo_days.shape[0], n_hist + FUTURE_WEEKS), np.nan, dtype=np.float32)
    out[:, :n_hist] = panel.promo_days
    key = pd.MultiIndex.from_frame(panel.series[["store_nbr", "item_nbr"]])
    row = key.get_indexer(pd.MultiIndex.from_frame(flags[["store_nbr", "item_nbr"]]))
    col = ((flags.week_start - panel.weeks[0]).dt.days // 7).to_numpy()
    for k in (0, 1):                                     # the two weeks the plan covers in full
        target_col = n_hist + k
        sel = (row >= 0) & (col == target_col)
        out[:, target_col] = 0.0                         # a series with no promoted day in the plan is not promoted
        out[row[sel], target_col] = flags.promo_days.to_numpy()[sel]
    return out
