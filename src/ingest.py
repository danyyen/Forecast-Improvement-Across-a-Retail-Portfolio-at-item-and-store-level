"""Step 1 of the pipeline: turn the raw CSV files into typed Parquet files.

The sales file is 4.7 GB and 125 million rows. Reading it as CSV takes about half
a minute for every question we ask of it. Parquet keeps the same data, stores it
by column with the right types, and answers the same questions in a few seconds.
Nothing is changed or filtered here. Cleaning happens later, on purpose, so the
raw record stays intact and every cleaning rule can be audited.

Run from the project root:
    python -m src.ingest
"""
from __future__ import annotations

import time

import duckdb

from src import config

TRAIN_TYPES = {
    "id": "BIGINT",
    "date": "DATE",
    "store_nbr": "SMALLINT",
    "item_nbr": "INTEGER",
    "unit_sales": "DOUBLE",
    "onpromotion": "BOOLEAN",
}

SMALL_FILES = {
    "stores": {"store_nbr": "SMALLINT", "cluster": "SMALLINT"},
    "items": {"item_nbr": "INTEGER", "class": "INTEGER", "perishable": "BOOLEAN"},
    "oil": {"date": "DATE", "dcoilwtico": "DOUBLE"},
    "transactions": {"date": "DATE", "store_nbr": "SMALLINT", "transactions": "INTEGER"},
    "holidays_events": {"date": "DATE", "transferred": "BOOLEAN"},
    "test": {"id": "BIGINT", "date": "DATE", "store_nbr": "SMALLINT",
             "item_nbr": "INTEGER", "onpromotion": "BOOLEAN"},
}


def _to_parquet(con: duckdb.DuckDBPyConnection, name: str, types: dict) -> int:
    src = config.RAW / f"{name}.csv"
    dst = config.INTERIM / f"{name}.parquet"
    type_sql = ", ".join(f"'{k}': '{v}'" for k, v in types.items())
    con.execute(
        f"""
        COPY (SELECT * FROM read_csv('{src.as_posix()}', header = true, types = {{{type_sql}}}))
        TO '{dst.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 1000000)
        """
    )
    return con.execute(f"SELECT count(*) FROM read_parquet('{dst.as_posix()}')").fetchone()[0]


def main() -> None:
    config.INTERIM.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA enable_progress_bar = false")

    for name, types in {"train": TRAIN_TYPES, **SMALL_FILES}.items():
        t0 = time.time()
        rows = _to_parquet(con, name, types)
        print(f"{name:<16}{rows:>14,} rows   {time.time() - t0:5.1f}s")


if __name__ == "__main__":
    main()
