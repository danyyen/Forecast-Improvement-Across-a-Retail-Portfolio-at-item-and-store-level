"""Step 2 of the pipeline: build the weekly demand history.

The raw feed is daily and only has a row when something sold. That creates five
problems a planner has to solve before any forecast means anything:

1. A week with no row is not always a week with zero demand. If the store was
   closed or not reporting, the demand is unknown, not zero.
2. A week with no row before an item was launched, or after it was delisted,
   is not zero demand either. The item simply did not exist at that store.
3. A week with no row for hundreds of established items at once is the feed
   losing them. Those weeks are also unknown.
4. Partial weeks at either end of the feed look like a sales crash.
5. A handful of extreme lines (bulk orders, keying errors) can swamp a series.

Each rule below handles one of those, and every rule keeps the original number
next to the adjusted one so the change can be audited.

Run from the project root:
    python -m src.build_weekly
"""
from __future__ import annotations

import time
from pathlib import Path

import duckdb

from src import config

# Outlier rule. A week is treated as a one off when it is above the unit floor and
# more than OUTLIER_MULTIPLE times the busier of two reference levels: the
# item's own 95th percentile week at that store, and the busiest of the four
# weeks either side. Using both keeps real seasonal peaks (Christmas goods build
# over several weeks) and removes bulk orders and keying errors that appear in
# one week and vanish the next. Calibrated on the full history: 273 store item
# weeks out of 26.9 million, about 0.07% of units. Looser settings (5 to 10
# times) started cutting genuine December peaks.
OUTLIER_MULTIPLE = 20
OUTLIER_FLOOR_UNITS = 500
OUTLIER_NEIGHBOUR_WEEKS = 4
MIN_NONZERO_WEEKS_FOR_OUTLIER_RULE = 26

# An item and store with no sale for this many weeks at the end of the history is
# treated as dormant (delisted or out of range) and is not zero filled forward.
DORMANT_AFTER_WEEKS = 8

# Feed gap rule. A broadly sold item (it normally sells in at least 8 stores in a
# week, over at least 30 weeks) is "absent" in a week when it sells in fewer than
# 30% of its usual number of stores. One item going absent is ordinary: seasonal
# goods, delistings, supplier problems. In a normal week only 1.5% to 4.5% of
# such items are absent. In four stretches of 2014 and 2015 it was 23% to 28%, with
# produce, beverages and home care vanishing together. A supermarket does not
# stop selling hundreds of staples in every store at once, so a week where more
# than 10% of broad items are absent is a feed gap. The items that vanished with
# the group (their absence began within two weeks of the gap starting) are
# treated as unknown, not as zero, until they return. One week either side is
# also masked because the weeks where coverage switches on or off are only
# partly reported. Items absent for their own reasons keep their zeros.
GAP_MIN_TYPICAL_STORES = 8
GAP_MIN_SELLING_WEEKS = 30
GAP_BREADTH_FRACTION = 0.3
GAP_WEEK_SHARE = 0.10


def build(
    train_path: Path,
    out_dir: Path,
    first_week: str = "2013-01-07",
    last_week: str = config.LAST_COMPLETE_WEEK,
    outlier_multiple: float = OUTLIER_MULTIPLE,
    outlier_floor: float = OUTLIER_FLOOR_UNITS,
    promo_known_from: str = config.PROMO_TRACKING_START,
    con: duckdb.DuckDBPyConnection | None = None,
) -> dict:
    """Build the weekly tables and return a dict of reconciliation numbers."""
    out_dir.mkdir(parents=True, exist_ok=True)
    con = con or duckdb.connect()
    con.execute("PRAGMA enable_progress_bar = false")
    src = train_path.as_posix()

    # Weekly sales, one row per store, item and week with at least one sale.
    con.execute(f"""
        CREATE OR REPLACE TABLE sales_week AS
        SELECT date_trunc('week', date)::DATE                       AS week_start,
               store_nbr, item_nbr,
               SUM(GREATEST(unit_sales, 0))                         AS units_gross,
               SUM(LEAST(unit_sales, 0))                            AS units_returned,
               COUNT(*)                                             AS sale_days,
               SUM(CASE WHEN onpromotion THEN 1 ELSE 0 END)         AS promo_days
        FROM read_parquet('{src}')
        WHERE date >= DATE '{first_week}' AND date < DATE '{last_week}' + INTERVAL 7 DAY
        GROUP BY ALL
    """)

    # Which days did each store report anything at all? A store with no rows on a
    # day was closed or not reporting. Transactions are also zero on those days
    # (checked in the profile), so they are treated as missing, never as zero.
    con.execute(f"""
        CREATE OR REPLACE TABLE store_day AS
        SELECT DISTINCT store_nbr, date
        FROM read_parquet('{src}')
        WHERE date >= DATE '{first_week}' AND date < DATE '{last_week}' + INTERVAL 7 DAY
    """)

    # Days when most of the network is shut (Christmas Day, New Year's Day). Those
    # are planned closures and should not make a store week look incomplete. The
    # rule is read from the data: fewer than half of the live stores reported.
    con.execute(f"""
        CREATE OR REPLACE TABLE network_closure_day AS
        WITH life AS (SELECT store_nbr, MIN(date) AS d0, MAX(date) AS d1 FROM store_day GROUP BY ALL),
        cal AS (
            SELECT UNNEST(generate_series(DATE '{first_week}',
                                          DATE '{last_week}' + INTERVAL 6 DAY, INTERVAL 1 DAY))::DATE AS date
        ),
        alive AS (
            SELECT c.date, COUNT(*) AS stores_alive
            FROM cal c JOIN life l ON c.date BETWEEN l.d0 AND l.d1 GROUP BY ALL
        ),
        rep AS (SELECT date, COUNT(*) AS stores_reporting FROM store_day GROUP BY ALL)
        SELECT a.date, a.stores_alive, COALESCE(r.stores_reporting, 0) AS stores_reporting
        FROM alive a LEFT JOIN rep r USING (date)
        WHERE COALESCE(r.stores_reporting, 0) < 0.5 * a.stores_alive
    """)

    con.execute("""
        CREATE OR REPLACE TABLE store_week AS
        WITH d AS (
            SELECT s.store_nbr, date_trunc('week', s.date)::DATE AS week_start,
                   COUNT(*) AS days_reporting
            FROM store_day s
            WHERE s.date NOT IN (SELECT date FROM network_closure_day)
            GROUP BY ALL
        ),
        closed AS (
            SELECT date_trunc('week', date)::DATE AS week_start, COUNT(*) AS closure_days
            FROM network_closure_day GROUP BY ALL
        ),
        life AS (SELECT store_nbr, MIN(week_start) AS w0, MAX(week_start) AS w1 FROM d GROUP BY ALL),
        grid AS (
            SELECT store_nbr, UNNEST(generate_series(w0, w1, INTERVAL 7 DAY))::DATE AS week_start
            FROM life
        )
        SELECT g.store_nbr, g.week_start,
               COALESCE(d.days_reporting, 0) AS days_reporting,
               7 - COALESCE(c.closure_days, 0) AS days_expected
        FROM grid g
        LEFT JOIN d USING (store_nbr, week_start)
        LEFT JOIN closed c USING (week_start)
    """)
    con.execute("""
        CREATE OR REPLACE TABLE store_week_status AS
        SELECT *, CASE WHEN days_reporting >= days_expected THEN 'ok'
                       WHEN days_reporting = 0              THEN 'closed_or_missing'
                       ELSE 'partial' END AS status
        FROM store_week
    """)

    # Item and store pairs: when did each one first and last sell, and is it
    # still alive at the end of the history?
    con.execute(f"""
        CREATE OR REPLACE TABLE pair AS
        SELECT store_nbr, item_nbr,
               MIN(week_start) AS first_week, MAX(week_start) AS last_week_seen,
               COUNT(*) AS weeks_with_sales, SUM(units_gross) AS total_units,
               MAX(week_start) >= DATE '{last_week}' - INTERVAL {7 * (DORMANT_AFTER_WEEKS - 1)} DAY AS is_active
        FROM sales_week GROUP BY ALL
    """)

    # Zero filled grid. Fill only between launch and the last sale, or to the end
    # of the history when the item is still selling. Weeks where the store was not
    # fully reporting stay as missing.
    con.execute(f"""
        CREATE OR REPLACE TABLE weekly_grid AS
        SELECT p.store_nbr, p.item_nbr, s.week_start, s.status AS store_week_status
        FROM pair p
        JOIN store_week_status s
          ON s.store_nbr = p.store_nbr
         AND s.week_start >= p.first_week
         AND s.week_start <= CASE WHEN p.is_active THEN DATE '{last_week}' ELSE p.last_week_seen END
    """)

    # Per series level used by the outlier rule: the 95th percentile of the weeks
    # when the item actually sold, with the single biggest week left out. Without
    # that, one huge week lifts its own benchmark and hides itself, which is easy
    # to see in a series with only a few dozen selling weeks.
    con.execute("""
        CREATE OR REPLACE TABLE series_level AS
        WITH s AS (
            SELECT store_nbr, item_nbr,
                   list_sort(list(units_gross) FILTER (WHERE units_gross > 0)) AS v
            FROM sales_week GROUP BY ALL
        )
        SELECT store_nbr, item_nbr,
               COALESCE(len(v), 0) AS nonzero_weeks,
               CASE WHEN len(v) >= 2
                    THEN list_aggregate(v[1:len(v) - 1], 'quantile_cont', 0.95) END AS p95_nonzero
        FROM s
    """)

    n = OUTLIER_NEIGHBOUR_WEEKS
    con.execute(f"""
        CREATE OR REPLACE TABLE weekly_stage AS
        WITH joined AS (
            SELECT g.week_start, g.store_nbr, g.item_nbr, g.store_week_status,
                   w.units_gross, COALESCE(w.units_returned, 0) AS units_returned,
                   COALESCE(w.sale_days, 0) AS sale_days,
                   COALESCE(w.promo_days, 0) AS promo_days,
                   l.nonzero_weeks, l.p95_nonzero,
                   GREATEST(
                       COALESCE(MAX(w.units_gross) OVER (PARTITION BY g.store_nbr, g.item_nbr
                                ORDER BY g.week_start ROWS BETWEEN {n} PRECEDING AND 1 PRECEDING), 0),
                       COALESCE(MAX(w.units_gross) OVER (PARTITION BY g.store_nbr, g.item_nbr
                                ORDER BY g.week_start ROWS BETWEEN 1 FOLLOWING AND {n} FOLLOWING), 0)
                   ) AS neighbour_max
            FROM weekly_grid g
            LEFT JOIN sales_week w USING (week_start, store_nbr, item_nbr)
            JOIN series_level l USING (store_nbr, item_nbr)
        ),
        flagged AS (
            SELECT *, GREATEST(neighbour_max, p95_nonzero) AS normal_busy_week,
                   (nonzero_weeks >= {MIN_NONZERO_WEEKS_FOR_OUTLIER_RULE}
                    AND units_gross > {outlier_floor}
                    AND units_gross > {outlier_multiple} * GREATEST(neighbour_max, p95_nonzero)) AS is_outlier
            FROM joined
        )
        SELECT week_start, store_nbr, item_nbr,
               store_week_status,
               -- raw weekly units. Zero when the store reported and nothing sold,
               -- missing when the store was not fully reporting.
               CASE WHEN store_week_status = 'ok' THEN COALESCE(units_gross, 0) ELSE units_gross END AS units_raw,
               units_returned,
               sale_days,
               promo_days,
               (week_start >= DATE '{promo_known_from}' + INTERVAL 6 DAY) AS promo_tracked,
               is_outlier,
               normal_busy_week,
               -- the number every forecast model learns from
               CASE WHEN store_week_status <> 'ok' THEN NULL
                    WHEN is_outlier THEN normal_busy_week
                    ELSE COALESCE(units_gross, 0) END AS units
        FROM flagged
    """)

    _mark_feed_gaps(con)

    # Items and stores are small, so the pair summary carries the status that
    # later phases use to decide what is worth forecasting.
    con.execute("""
        CREATE OR REPLACE TABLE pair_summary AS
        WITH life AS (
            SELECT store_nbr, item_nbr,
                   COUNT(*) AS weeks_in_life,
                   COUNT(units) AS usable_weeks
            FROM weekly_demand GROUP BY ALL
        )
        SELECT p.*, l.p95_nonzero, f.weeks_in_life, f.usable_weeks
        FROM pair p
        JOIN series_level l USING (store_nbr, item_nbr)
        JOIN life f USING (store_nbr, item_nbr)
    """)

    for table in ("weekly_demand", "store_week_status", "pair_summary", "network_closure_day",
                  "feed_gap_week", "absence_by_week"):
        con.execute(f"""
            COPY (SELECT * FROM {table} ORDER BY ALL)
            TO '{(out_dir / (table + '.parquet')).as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """)

    return reconcile(con, src, first_week, last_week)


def _mark_feed_gaps(con: duckdb.DuckDBPyConnection) -> None:
    """Find weeks when the feed lost a large group of items, and blank those weeks.

    Reads weekly_stage and writes feed_gap_week (the weeks found) and the final
    weekly_demand table, where affected item weeks carry no usable units.
    """
    con.execute("""
        CREATE OR REPLACE TABLE item_breadth AS
        SELECT item_nbr, week_start, COUNT(*) FILTER (WHERE units_raw > 0) AS stores_selling
        FROM weekly_stage WHERE store_week_status = 'ok' GROUP BY ALL
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE item_typical AS
        SELECT item_nbr,
               median(stores_selling) FILTER (WHERE stores_selling > 0) AS typical_stores,
               COUNT(*) FILTER (WHERE stores_selling > 0) AS selling_weeks,
               MIN(week_start) FILTER (WHERE stores_selling > 0) AS w0,
               MAX(week_start) FILTER (WHERE stores_selling > 0) AS w1
        FROM item_breadth GROUP BY ALL
        HAVING median(stores_selling) FILTER (WHERE stores_selling > 0) >= {GAP_MIN_TYPICAL_STORES}
           AND COUNT(*) FILTER (WHERE stores_selling > 0) >= {GAP_MIN_SELLING_WEEKS}
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE item_absent AS
        SELECT b.item_nbr, b.week_start
        FROM item_breadth b JOIN item_typical t USING (item_nbr)
        WHERE b.week_start BETWEEN t.w0 AND t.w1
          AND b.stores_selling < {GAP_BREADTH_FRACTION} * t.typical_stores
    """)
    con.execute("""
        CREATE OR REPLACE TABLE absence_by_week AS
        WITH alive AS (
            SELECT b.week_start, COUNT(*) AS broad_items
            FROM item_breadth b JOIN item_typical t USING (item_nbr)
            WHERE b.week_start BETWEEN t.w0 AND t.w1 GROUP BY ALL
        ),
        absent AS (SELECT week_start, COUNT(*) AS absent_items FROM item_absent GROUP BY ALL)
        SELECT a.week_start, a.broad_items, COALESCE(x.absent_items, 0) AS absent_items,
               COALESCE(x.absent_items, 0) * 1.0 / a.broad_items AS absent_share
        FROM alive a LEFT JOIN absent x USING (week_start)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE feed_gap_week AS
        SELECT * FROM absence_by_week WHERE absent_share > {GAP_WEEK_SHARE}
    """)
    # Which items lost coverage with the group? Group each item's consecutive absent
    # weeks into one stretch, and keep a stretch only when it began within two weeks
    # of the start of a gap run. An item that was already absent for its own reasons
    # when the gap hit, such as a seasonal good, keeps its zeros. A kept stretch is
    # blanked until the item returns, plus one week either side for the partly
    # covered weeks where the feed switches off or on.
    con.execute("""
        CREATE OR REPLACE TABLE gap_run AS
        WITH g AS (
            SELECT week_start,
                   date_diff('week', DATE '2000-01-03', week_start)
                     - row_number() OVER (ORDER BY week_start) AS stretch
            FROM feed_gap_week
        )
        SELECT MIN(week_start) AS run_start, MAX(week_start) AS run_end FROM g GROUP BY stretch
    """)
    con.execute("""
        CREATE OR REPLACE TABLE item_feed_gap AS
        WITH a AS (
            SELECT item_nbr, week_start,
                   date_diff('week', DATE '2000-01-03', week_start)
                     - row_number() OVER (PARTITION BY item_nbr ORDER BY week_start) AS stretch
            FROM item_absent
        ),
        stretches AS (
            SELECT item_nbr, MIN(week_start) AS s_start, MAX(week_start) AS s_end FROM a GROUP BY item_nbr, stretch
        ),
        hit AS (
            SELECT s.item_nbr, s.s_start, s.s_end
            FROM stretches s JOIN gap_run r
              ON s.s_start BETWEEN r.run_start - INTERVAL 14 DAY AND r.run_start + INTERVAL 14 DAY
        )
        SELECT DISTINCT item_nbr,
               UNNEST(generate_series(s_start - INTERVAL 7 DAY, s_end + INTERVAL 7 DAY, INTERVAL 7 DAY))::DATE AS week_start
        FROM hit
    """)
    con.execute("""
        CREATE OR REPLACE TABLE weekly_demand AS
        SELECT s.week_start, s.store_nbr, s.item_nbr, s.store_week_status,
               (g.item_nbr IS NOT NULL) AS item_feed_gap,
               s.units_raw, s.units_returned, s.sale_days, s.promo_days, s.promo_tracked,
               s.is_outlier, s.normal_busy_week,
               -- the number every forecast model learns from. Missing, not zero, when
               -- the store was dark or the item was lost from the feed that week.
               CASE WHEN g.item_nbr IS NOT NULL THEN NULL ELSE s.units END AS units
        FROM weekly_stage s
        LEFT JOIN item_feed_gap g ON g.item_nbr = s.item_nbr AND g.week_start = s.week_start
    """)


def reconcile(con: duckdb.DuckDBPyConnection, src: str, first_week: str, last_week: str) -> dict:
    """Totals that must tie back to the raw file."""
    raw_units, raw_returns = con.execute(f"""
        SELECT SUM(GREATEST(unit_sales, 0)), SUM(LEAST(unit_sales, 0))
        FROM read_parquet('{src}')
        WHERE date >= DATE '{first_week}' AND date < DATE '{last_week}' + INTERVAL 7 DAY
    """).fetchone()
    wk_units, wk_returns = con.execute(
        "SELECT SUM(units_gross), SUM(units_returned) FROM sales_week"
    ).fetchone()
    store_dark, feed_gap, usable = con.execute("""
        SELECT SUM(CASE WHEN store_week_status <> 'ok' THEN units_raw END),
               SUM(CASE WHEN store_week_status = 'ok' AND item_feed_gap THEN units_raw END),
               SUM(units_raw) FILTER (WHERE units IS NOT NULL)
        FROM weekly_demand
    """).fetchone()
    return {
        "raw_units": raw_units, "weekly_units": wk_units,
        "raw_returns": raw_returns, "weekly_returns": wk_returns,
        "units_in_store_outage_weeks": store_dark or 0.0,
        "units_in_feed_gap_weeks": feed_gap or 0.0,
        "units_usable_before_outlier_cap": usable,
    }


def write_anomaly_log(con: duckdb.DuckDBPyConnection, items_path: Path, out_csv: Path) -> int:
    """Every change the outlier rule made, one row each, for the audit trail."""
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
        COPY (
            SELECT d.week_start, d.store_nbr, d.item_nbr, i.family,
                   d.units_raw AS original_units, d.units AS replaced_with,
                   d.units_raw - d.units AS units_removed, d.promo_days,
                   'above {OUTLIER_FLOOR_UNITS} units and {OUTLIER_MULTIPLE:g}x the normal busy week' AS rule
            FROM weekly_demand d
            LEFT JOIN read_parquet('{items_path.as_posix()}') i USING (item_nbr)
            WHERE d.is_outlier
            ORDER BY units_removed DESC
        ) TO '{out_csv.as_posix()}' (HEADER, DELIMITER ',')
    """)
    return con.execute("SELECT COUNT(*) FROM weekly_demand WHERE is_outlier").fetchone()[0]


def write_feed_gap_log(con: duckdb.DuckDBPyConnection, out_csv: Path) -> int:
    """The weeks the feed lost a block of items, with how big the loss was."""
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
        COPY (
            SELECT g.week_start, g.broad_items, g.absent_items,
                   ROUND(100 * g.absent_share, 1) AS pct_of_broad_items_absent,
                   (SELECT COUNT(*) FROM weekly_demand d
                     WHERE d.week_start = g.week_start AND d.item_feed_gap) AS item_store_weeks_blanked
            FROM feed_gap_week g ORDER BY g.week_start
        ) TO '{out_csv.as_posix()}' (HEADER, DELIMITER ',')
    """)
    return con.execute("SELECT COUNT(*) FROM feed_gap_week").fetchone()[0]


def main() -> None:
    t0 = time.time()
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    tmp = config.INTERIM / "_duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"PRAGMA temp_directory = '{tmp.as_posix()}'")

    rec = build(config.INTERIM / "train.parquet", config.PROCESSED, con=con)
    for k, v in rec.items():
        print(f"{k:<24}{v:>20,.1f}")
    n_logged = write_anomaly_log(con, config.INTERIM / "items.parquet", config.OUTPUTS / "anomaly_log.csv")
    print(f"{'outlier weeks logged':<24}{n_logged:>20,}")
    n_gap = write_feed_gap_log(con, config.OUTPUTS / "feed_gap_log.csv")
    print(f"{'feed gap weeks found':<24}{n_gap:>20,}")
    print(f"finished in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
