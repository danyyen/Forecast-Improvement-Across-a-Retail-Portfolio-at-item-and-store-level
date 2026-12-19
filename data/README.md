# Data

The sales data is the Corporación Favorita grocery sales set that was released for a public forecasting competition. It is not stored in the repository because the training file alone is 4.7 GB.

To rebuild the project from scratch:

1. Put the eight CSV files in `data/raw_data/`: `train.csv`, `test.csv`, `stores.csv`, `items.csv`, `transactions.csv`, `oil.csv`, `holidays_events.csv` and `sample_submission.csv`.
2. Run `python -m src.ingest` to convert them to Parquet in `data/interim/`.
3. Run `python -m src.build_weekly` to build the cleaned weekly history in `data/processed/`.

`data/interim/` and `data/processed/` are rebuilt by those two commands and are not tracked.

What each file holds is described in `data description.md` at the project root.
