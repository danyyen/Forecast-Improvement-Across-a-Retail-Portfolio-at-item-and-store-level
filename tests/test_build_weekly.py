"""Checks for the weekly demand build, run against a tiny dataset where the right
answer is known. Each test names the planning problem it protects against.

    python -m pytest tests -q
"""
from __future__ import annotations

import duckdb
import pandas as pd
import pytest

from src import build_weekly

FIRST_WEEK = "2016-09-05"
LAST_WEEK = "2017-01-09"
OUTAGE_WEEK = pd.Timestamp("2016-11-07")      # store 2 reports nothing this week
SPIKE_WEEK = pd.Timestamp("2016-10-17")       # one bulk order at store 1
CHRISTMAS_WEEK = pd.Timestamp("2016-12-19")
NEW_YEAR_WEEK = pd.Timestamp("2016-12-26")


def _make_train() -> pd.DataFrame:
    rows = []
    days = pd.date_range("2016-08-31", "2017-01-15")   # starts mid week on purpose
    closed_days = {pd.Timestamp("2016-12-25"), pd.Timestamp("2017-01-01")}
    outage = pd.date_range(OUTAGE_WEEK, OUTAGE_WEEK + pd.Timedelta(days=6))

    for d in days:
        if d in closed_days:
            continue
        for store in (1, 2):
            if store == 2 and d in outage:
                continue
            units = 10.0
            if store == 2 and d == pd.Timestamp("2016-10-05"):
                units = -2.0                                  # a return
            rows.append((d, store, 100, units, d >= pd.Timestamp("2016-10-03")))

    # item 200: sells three times, so the weeks in between are true zeros
    for d in ("2016-09-06", "2016-11-22", "2017-01-03"):
        rows.append((pd.Timestamp(d), 1, 200, 4.0, False))
    # item 300: sells once, early, then never again, so it is delisted
    rows.append((pd.Timestamp("2016-09-06"), 1, 300, 6.0, False))
    # a bulk order on a normally steady item
    rows.append((pd.Timestamp("2016-10-18"), 1, 400, 5000.0, False))
    for d in pd.date_range("2016-09-05", "2017-01-15"):
        if d in closed_days or d == pd.Timestamp("2016-10-18"):
            continue
        rows.append((d, 1, 400, 10.0, False))

    df = pd.DataFrame(rows, columns=["date", "store_nbr", "item_nbr", "unit_sales", "onpromotion"])
    # the promotion flag is blank before tracking begins, as in the real feed
    df["onpromotion"] = df["onpromotion"].astype("object")
    df.loc[df["date"] < pd.Timestamp("2016-10-03"), "onpromotion"] = None
    df["date"] = df["date"].dt.date
    return df


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("weekly")
    train = tmp / "train.parquet"
    df = _make_train()
    con = duckdb.connect()
    con.register("df", df)
    con.execute(f"""
        COPY (SELECT CAST(date AS DATE) AS date, CAST(store_nbr AS SMALLINT) AS store_nbr,
                     CAST(item_nbr AS INTEGER) AS item_nbr, CAST(unit_sales AS DOUBLE) AS unit_sales,
                     CAST(onpromotion AS BOOLEAN) AS onpromotion FROM df)
        TO '{train.as_posix()}' (FORMAT PARQUET)
    """)
    mp = pytest.MonkeyPatch()
    mp.setattr(build_weekly, "MIN_NONZERO_WEEKS_FOR_OUTLIER_RULE", 5)
    rec = build_weekly.build(
        train, tmp / "out", first_week=FIRST_WEEK, last_week=LAST_WEEK,
        promo_known_from="2016-10-03", con=con,
    )
    yield con, rec
    mp.undo()


def _weekly(con, **where):
    clauses = " AND ".join(f"{k} = {v!r}" if not isinstance(v, pd.Timestamp) else f"{k} = DATE '{v.date()}'"
                           for k, v in where.items())
    return con.execute(f"SELECT * FROM weekly_demand WHERE {clauses} ORDER BY week_start").df()


def test_units_tie_back_to_the_raw_feed(built):
    """Nothing is created or lost when daily rows become weekly rows."""
    _, rec = built
    assert rec["weekly_units"] == pytest.approx(rec["raw_units"])
    assert rec["weekly_returns"] == pytest.approx(rec["raw_returns"])
    assert rec["raw_returns"] == -2.0


def test_partial_week_at_the_start_is_dropped(built):
    """A feed that starts on a Wednesday must not produce a half week of 'low demand'."""
    con, _ = built
    first = con.execute("SELECT MIN(week_start) FROM weekly_demand").fetchone()[0]
    assert str(first) == FIRST_WEEK


def test_no_duplicate_series_weeks(built):
    con, _ = built
    dup = con.execute("""SELECT COUNT(*) - COUNT(DISTINCT (week_start, store_nbr, item_nbr))
                         FROM weekly_demand""").fetchone()[0]
    assert dup == 0


def test_christmas_and_new_year_are_planned_closures_not_outages(built):
    """Closing on 25 December and 1 January is normal. It must not mask the week."""
    con, _ = built
    closures = con.execute("SELECT strftime(date, '%m-%d') FROM network_closure_day ORDER BY date").fetchall()
    assert [c[0] for c in closures] == ["12-25", "01-01"]
    status = con.execute("""SELECT week_start, status FROM store_week_status
                            WHERE store_nbr = 1 AND week_start IN (DATE '2016-12-19', DATE '2016-12-26')""").df()
    assert set(status["status"]) == {"ok"}


def test_store_outage_is_missing_not_zero(built):
    """A dark store week has unknown demand. Treating it as zero would teach the model a false crash."""
    con, _ = built
    dark = _weekly(con, store_nbr=2, item_nbr=100, week_start=OUTAGE_WEEK)
    assert dark["store_week_status"].iloc[0] == "closed_or_missing"
    assert pd.isna(dark["units"].iloc[0])
    lit = _weekly(con, store_nbr=1, item_nbr=100, week_start=OUTAGE_WEEK)
    assert lit["store_week_status"].iloc[0] == "ok"
    assert lit["units"].iloc[0] == 70.0


def test_zeros_are_filled_only_inside_an_items_life(built):
    """Weeks between sales are true zeros. Weeks before the first sale are not."""
    con, _ = built
    item = con.execute("""SELECT week_start, units FROM weekly_demand
                          WHERE store_nbr = 1 AND item_nbr = 200 ORDER BY week_start""").df()
    assert str(item["week_start"].min().date()) == FIRST_WEEK
    middle = item[item["week_start"] == pd.Timestamp("2016-10-10")]
    assert middle["units"].iloc[0] == 0.0
    assert item["units"].iloc[0] == 4.0


def test_delisted_item_is_not_filled_forward(built):
    """An item that stopped selling months ago should not appear as a long run of zeros."""
    con, _ = built
    last = con.execute("""SELECT MAX(week_start) FROM weekly_demand
                          WHERE store_nbr = 1 AND item_nbr = 300""").fetchone()[0]
    assert str(last) == FIRST_WEEK
    flag = con.execute("SELECT is_active FROM pair_summary WHERE store_nbr = 1 AND item_nbr = 300").fetchone()[0]
    assert flag is False


def test_bulk_order_is_capped_and_the_original_is_kept(built):
    """One 5,000 unit order on an item that sells 70 a week is not demand a forecast should chase."""
    con, _ = built
    row = _weekly(con, store_nbr=1, item_nbr=400, week_start=SPIKE_WEEK)
    assert bool(row["is_outlier"].iloc[0])
    assert row["units_raw"].iloc[0] > 5000
    assert row["units"].iloc[0] == pytest.approx(70.0)


def test_normal_weeks_are_not_touched_by_the_outlier_rule(built):
    con, _ = built
    n = con.execute("""SELECT COUNT(*) FROM weekly_demand
                       WHERE is_outlier AND NOT (item_nbr = 400 AND week_start = DATE '2016-10-17')""").fetchone()[0]
    assert n == 0


@pytest.fixture(scope="module")
def built_gap(tmp_path_factory):
    """10 stores and 20 items, every store selling every item daily for 40 weeks.

    Items 0 to 7 vanish together for weeks 15 to 19, a feed gap. Item 8 alone has a
    six week off season, which is ordinary and has to stay a true zero. Item 9 went
    quiet in week 10, well before the gap, and stays quiet through it. Its zeros are
    its own and must not be blanked just because the feed gap overlaps them.
    """
    tmp = tmp_path_factory.mktemp("gap")
    first = pd.Timestamp("2016-01-04")
    days = pd.date_range(first, periods=280)
    df = pd.MultiIndex.from_product([days, range(1, 11), range(1000, 1020)],
                                    names=["date", "store_nbr", "item_nbr"]).to_frame(index=False)
    week = (df["date"] - first).dt.days // 7
    item = df["item_nbr"] - 1000
    vanished = (item <= 7) & week.between(15, 19)
    off_season = (item == 8) & week.between(25, 30)
    quiet_before = (item == 9) & week.between(10, 25)
    df = df[~(vanished | off_season | quiet_before)].copy()
    df["unit_sales"] = 3.0
    df["onpromotion"] = False
    df["date"] = df["date"].dt.date

    con = duckdb.connect()
    con.register("df", df)
    train = tmp / "train.parquet"
    con.execute(f"""
        COPY (SELECT CAST(date AS DATE) AS date, CAST(store_nbr AS SMALLINT) AS store_nbr,
                     CAST(item_nbr AS INTEGER) AS item_nbr, unit_sales, onpromotion FROM df)
        TO '{train.as_posix()}' (FORMAT PARQUET)
    """)
    build_weekly.build(train, tmp / "out", first_week="2016-01-04", last_week="2016-10-03", con=con)
    return con, first


def test_feed_gap_weeks_are_found(built_gap):
    """When 40% of the range disappears at once, that is the feed, not demand."""
    con, first = built_gap
    weeks = con.execute("SELECT week_start FROM feed_gap_week ORDER BY week_start").df()["week_start"]
    expected = [first + pd.Timedelta(weeks=k) for k in range(15, 20)]
    assert list(pd.to_datetime(weeks)) == expected


def test_items_lost_in_a_feed_gap_are_missing_not_zero(built_gap):
    """The gap weeks, and one week either side, carry no usable units for the lost items."""
    con, first = built_gap
    rows = con.execute("""SELECT week_start, units, item_feed_gap FROM weekly_demand
                          WHERE store_nbr = 1 AND item_nbr = 1000 ORDER BY week_start""").df()
    rows["week"] = (pd.to_datetime(rows["week_start"]) - first).dt.days // 7
    masked = rows[rows["units"].isna()]["week"].tolist()
    assert masked == list(range(14, 21))
    assert rows[~rows["units"].isna()]["units"].eq(21.0).all()


def test_one_item_off_season_stays_a_true_zero(built_gap):
    """A single item with no sales for six weeks is ordinary. Do not blank it."""
    con, first = built_gap
    rows = con.execute("""SELECT week_start, units FROM weekly_demand
                          WHERE store_nbr = 1 AND item_nbr = 1008 ORDER BY week_start""").df()
    rows["week"] = (pd.to_datetime(rows["week_start"]) - first).dt.days // 7
    off = rows[rows["week"].between(25, 30)]
    assert off["units"].eq(0.0).all()


def test_an_item_already_quiet_before_the_gap_keeps_its_zeros(built_gap):
    """Only items that vanished with the group are blanked. Others are not collateral."""
    con, first = built_gap
    rows = con.execute("""SELECT week_start, units FROM weekly_demand
                          WHERE store_nbr = 1 AND item_nbr = 1009 ORDER BY week_start""").df()
    rows["week"] = (pd.to_datetime(rows["week_start"]) - first).dt.days // 7
    quiet = rows[rows["week"].between(10, 25)]
    assert quiet["units"].eq(0.0).all()


def test_promotion_flags_are_only_trusted_after_tracking_starts(built):
    """A blank flag means 'not recorded'. Weeks before tracking must not be read as 'no promotion'."""
    con, _ = built
    tracked = con.execute("""SELECT MIN(week_start) FROM weekly_demand WHERE promo_tracked""").fetchone()[0]
    assert str(tracked) == "2016-10-10"
