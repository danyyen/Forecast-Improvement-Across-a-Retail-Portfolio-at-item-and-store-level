# %% [markdown]
# # Phase 1. Understanding the data
#
# This is the first thing I would do on any new planning engagement: find out what
# the history can and cannot tell us before anyone builds a forecast on it.
#
# Each section asks one question a demand planner would ask, shows the query that
# answers it, and draws one chart with one message.
#
# To run it in VS Code, click "Run Cell" above any block that starts with `# %%`.
# Run `python -m src.ingest` and `python -m src.build_weekly` first if the files in
# `data/interim` and `data/processed` do not exist yet.

# %%
import duckdb
import numpy as np
import pandas as pd

from src import config, viz

con = duckdb.connect()
con.execute("PRAGMA memory_limit = '20GB'")
con.execute("PRAGMA enable_progress_bar = false")

INTERIM = config.INTERIM.as_posix()
PROCESSED = config.PROCESSED.as_posix()
TRAIN = f"read_parquet('{INTERIM}/train.parquet')"
ITEMS = f"read_parquet('{INTERIM}/items.parquet')"
STORES = f"read_parquet('{INTERIM}/stores.parquet')"
WEEKLY = f"read_parquet('{PROCESSED}/weekly_demand.parquet')"
STORE_WEEK = f"read_parquet('{PROCESSED}/store_week_status.parquet')"
PAIRS = f"read_parquet('{PROCESSED}/pair_summary.parquet')"
CLOSURES = f"read_parquet('{PROCESSED}/network_closure_day.parquet')"
ABSENCE = f"read_parquet('{PROCESSED}/absence_by_week.parquet')"

# The sales data is complete from this week on (see section 2). Anything that
# compares one year with another, or needs the whole range present, uses this window.
CLEAN_FROM = "2015-06-08"

NUMBER_WORDS = {3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def q(sql: str) -> pd.DataFrame:
    return con.execute(sql).df()


# %% [markdown]
# ## 1. What is in the box?
#
# 125 million daily sales lines, 54 stores, 4,036 items, from 1 January 2013 to
# 15 August 2017. The data only has a row when something sold, so a missing row
# can mean zero demand, a closed store, an item that was not on the shelf, or a
# problem in the data. Most of the work in this phase is telling those apart.

# %%
q(f"""
SELECT COUNT(*) AS sales_lines, MIN(date) AS first_day, MAX(date) AS last_day,
       COUNT(DISTINCT store_nbr) AS stores, COUNT(DISTINCT item_nbr) AS items,
       ROUND(SUM(GREATEST(unit_sales, 0)) / 1e6) AS million_units
FROM {TRAIN}
""")

# %% [markdown]
# ## 2. Is the data complete?
#
# For every week, count the items that sell regularly (in at least 8 stores) and see
# how many of them have no sales anywhere. In a normal week a few are missing:
# seasonal goods, delistings, supplier problems. A week where a large share is
# missing at once is not a business event. A supermarket does not stop selling
# hundreds of staples in every store in the same week.

# %%
absence = q(f"SELECT week_start, absent_share FROM {ABSENCE} ORDER BY week_start")
absence["week_start"] = pd.to_datetime(absence["week_start"])
absence["pct"] = 100 * absence.absent_share
absence["gap"] = absence.absent_share > 0.10
low, high = absence[~absence.gap].pct.quantile([0.05, 0.95])
typical_gap = absence[absence.gap].pct.median()

episodes = absence[absence.gap].copy()
episodes["episode"] = (episodes.week_start.diff() > pd.Timedelta(days=7)).cumsum()
episodes = episodes.groupby("episode").agg(start=("week_start", "min"), end=("week_start", "max"),
                                           weeks=("week_start", "count"), peak=("pct", "max"))
episodes

# %% [markdown]
# Which items are they? Most entered the history in a single week, 30 December 2013.

# %%
hit_by_family = q(f"""
WITH first_seen AS (SELECT item_nbr, MIN(first_week) AS i0 FROM {PAIRS} GROUP BY 1),
     hit AS (SELECT DISTINCT item_nbr FROM {WEEKLY} WHERE item_feed_gap AND store_week_status = 'ok')
SELECT it.family, COUNT(*) AS items_hit_by_gaps,
       SUM(CASE WHEN f.i0 = DATE '2013-12-30' THEN 1 ELSE 0 END) AS entered_30_dec_2013
FROM hit h JOIN first_seen f USING (item_nbr) JOIN {ITEMS} it USING (item_nbr)
GROUP BY 1 ORDER BY 2 DESC
""")
hit_by_family.head(8)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    "A quarter of the product range disappeared from the sales data, four times",
    "Share of regularly sold items with no sales in any store, by week. We treat those weeks as unknown, not zero.",
)
ax = fig.add_axes([0.08, 0.12, 0.89, top - 0.12])
ax.axhspan(low, high, color="#ecebe5", lw=0)
ax.text(absence.week_start.min(), high + 1.2, f"Normal weeks: {low:.0f}% to {high:.0f}%", fontsize=11, color=viz.INK_SOFT)
ax.plot(absence.week_start, absence.pct, color=viz.CONTEXT, lw=2)
ax.fill_between(absence.week_start, 0, absence.pct, where=absence.gap, color=viz.BLUE, alpha=0.20, lw=0)
ax.plot(absence.week_start, absence.pct.where(absence.gap), color=viz.BLUE, lw=3)
for k, row in episodes.reset_index(drop=True).iterrows():
    mid = row.start + (row.end - row.start) / 2 + pd.Timedelta(days=3)
    # the first two episodes sit close together, so the first label goes to the left of its peak
    x_label, align = (row.start - pd.Timedelta(days=6), "right") if k == 0 else (mid, "center")
    ax.text(x_label, row.peak + 1.6, f"{int(row.weeks)} wks", ha=align, fontsize=12, fontweight="bold", color=viz.INK)
ax.set_ylim(0, 34)
ax.set_yticks([0, 10, 20, 30], ["0%", "10%", "20%", "30%"])
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2013, 2018)], [str(y) for y in range(2013, 2018)])
viz.light_grid(ax)
viz.source(fig, "Source: weekly sales history, January 2013 to August 2017.")
viz.save(fig, "p1_01_missing_items")

# %% [markdown]
# What this means. The history before June 2015 is incomplete for about a quarter
# of the range, and a week with no sales for those items is missing, not zero. The
# pipeline blanks those weeks so no model learns from them. Comparisons between
# years use the clean window from June 2015.

# %% [markdown]
# ## 3. Did demand grow because customers bought more, or because we sold more things in more places?
#
# A planner reading a chart of total volume sees steady growth and extends the
# line. That only works if the growth is repeatable. So split it into three parts:
# the stores and items that were already trading a year ago, new items in those
# same stores, and new stores. Compare the last two clean years, 52 weeks each.

# %%
Y1_START, Y2_START, Y2_LAST = "2015-08-17", "2016-08-15", "2017-08-07"
bridge = q(f"""
WITH store_start AS (SELECT store_nbr, MIN(week_start) AS s0 FROM {STORE_WEEK} GROUP BY 1),
     item_start  AS (SELECT item_nbr,  MIN(first_week) AS i0 FROM {PAIRS} GROUP BY 1)
SELECT CASE WHEN d.week_start < DATE '{Y2_START}' THEN 'year1' ELSE 'year2' END AS yr,
       CASE WHEN s.s0 > DATE '{Y1_START}' THEN 'new_stores'
            WHEN i.i0 > DATE '{Y1_START}' THEN 'new_items'
            ELSE 'original' END AS grp,
       SUM(d.units) / 1e6 AS million_units
FROM {WEEKLY} d
JOIN store_start s USING (store_nbr)
JOIN item_start i USING (item_nbr)
WHERE d.week_start >= DATE '{Y1_START}' AND d.week_start <= DATE '{Y2_LAST}'
GROUP BY ALL
""").pivot(index="grp", columns="yr", values="million_units")
bridge

# %% [markdown]
# Some store weeks are missing because a store was dark, which would make the second
# year look weaker than it was. Scale each store group by the share of its store
# weeks that reported. It is a small correction.

# %%
coverage = q(f"""
WITH store_start AS (SELECT store_nbr, MIN(week_start) AS s0 FROM {STORE_WEEK} GROUP BY 1)
SELECT CASE WHEN w.week_start < DATE '{Y2_START}' THEN 'year1' ELSE 'year2' END AS yr,
       CASE WHEN s.s0 > DATE '{Y1_START}' THEN 'new_stores' ELSE 'original' END AS store_group,
       AVG(CASE WHEN w.status = 'ok' THEN 1.0 ELSE 0.0 END) AS share_reporting
FROM {STORE_WEEK} w JOIN store_start s USING (store_nbr)
WHERE w.week_start >= DATE '{Y1_START}' AND w.week_start <= DATE '{Y2_LAST}'
GROUP BY ALL
""").pivot(index="store_group", columns="yr", values="share_reporting")
group_to_store_group = {"original": "original", "new_items": "original", "new_stores": "new_stores"}
adjusted = bridge.copy()
for grp, store_group in group_to_store_group.items():
    for yr in ("year1", "year2"):
        adjusted.loc[grp, yr] = bridge.loc[grp, yr] / coverage.loc[store_group, yr]
adjusted["change"] = adjusted["year2"] - adjusted["year1"]
adjusted.round(1)

# %%
start, end = adjusted["year1"].sum(), adjusted["year2"].sum()
total_growth = end / start - 1
original_change = adjusted.loc["original", "change"]
original_growth = original_change / adjusted.loc["original", "year1"]
steps = [
    ("Year to\nAug 2016", start, "total"),
    ("Same stores,\nsame items", original_change, "delta"),
    ("New items", adjusted.loc["new_items", "change"], "delta"),
    ("New stores", adjusted.loc["new_stores", "change"], "delta"),
    ("Year to\nAug 2017", end, "total"),
]
if original_growth < 0:
    headline = "Last year's growth came from new items and new stores"
    context = (f"Units sold in the 12 months to August, in millions. Total volume grew {total_growth:.0%}. "
               f"Stores and items that were already trading sold {abs(original_growth):.0%} less.")
else:
    headline = "Most of last year's growth came from new items and new stores"
    context = f"Units sold in the 12 months to August, in millions. Total volume grew {total_growth:.0%}."

fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(fig, headline, context)
ax = fig.add_axes([0.04, 0.17, 0.93, top - 0.17])
running = 0.0
for i, (label, value, kind) in enumerate(steps):
    if kind == "total":
        ax.bar(i, value, width=0.5, color=viz.CONTEXT)
        ax.text(i, value + 5, f"{value:,.0f}M", ha="center", va="bottom", fontsize=14, fontweight="bold")
        running = value
    else:
        bottom = running if value >= 0 else running + value
        ax.bar(i, abs(value), bottom=bottom, width=0.5, color=viz.BLUE if value >= 0 else viz.ORANGE)
        word = "Up" if value >= 0 else "Down"
        ax.text(i, max(running, running + value) + 5, f"{word} {abs(value):,.0f}M", ha="center", va="bottom",
                fontsize=14, fontweight="bold")
        running += value
    if i < len(steps) - 1:
        ax.plot([i + 0.25, i + 0.75], [running, running], color=viz.AXIS, lw=1)
ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=12)
ax.set_ylim(0, end * 1.14)
viz.quiet_value_axis(ax)
viz.source(fig, "Source: weekly sales history. Adjusted for weeks when a store was closed.")
viz.save(fig, "p1_02_growth_bridge")

# %% [markdown]
# What this means for planning. A model that learns "volume grows 9% a year" from a
# total will overforecast every item already on the shelf. Growth comes from range
# extension and store openings. Those are decisions the business makes, so the
# planning team should hear about them in advance and forecast them as events.

# %% [markdown]
# ## 4. Can we trust every store, every week?
#
# A store with no rows on a given day was closed or not reporting. The transactions
# file is also empty on those days, so there is no hidden sales source. If those
# weeks are read as zero demand, every model learns that stores randomly collapse.
# A store week is usable only if the store reported on every day the network was
# open. Christmas Day and New Year's Day are found in the data (fewer than half of
# the stores report) and treated as planned closures.

# %%
q(f"SELECT * FROM {CLOSURES} ORDER BY date")

# %%
sw = q(f"SELECT store_nbr, week_start, status FROM {STORE_WEEK}")
sw["week_start"] = pd.to_datetime(sw["week_start"])
dark = (sw[sw.status == "closed_or_missing"].groupby("store_nbr")
        .agg(start=("week_start", "min"), end=("week_start", "max"), weeks=("week_start", "count")))
dark = dark[dark.weeks >= 3].sort_values("start")
dark["end"] = dark["end"] + pd.Timedelta(days=7)
n_late = int((sw.groupby("store_nbr").week_start.min() > pd.Timestamp("2014-01-06")).sum())
dark

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"{NUMBER_WORDS.get(len(dark), len(dark))} stores went dark for weeks at a time",
    "Weeks with no sales reported. We treat them as unknown, not zero.",
)
ax = fig.add_axes([0.13, 0.13, 0.80, top - 0.13])
for row, (store, rec) in enumerate(dark.iterrows()):
    ax.barh(row, (rec.end - rec.start).days, left=rec.start, height=0.42, color=viz.BLUE)
    ax.text(rec.end + pd.Timedelta(days=18), row, f"{int(rec.weeks)} weeks", va="center", fontsize=12, color=viz.INK)
ax.set_yticks(range(len(dark)), [f"Store {s}" for s in dark.index], fontsize=12)
ax.invert_yaxis()
ax.set_xlim(pd.Timestamp("2013-01-01"), pd.Timestamp("2017-09-30"))
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2013, 2018)], [str(y) for y in range(2013, 2018)])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, f"Source: store reporting history, 54 stores. {n_late} more stores opened after 2014 began.")
viz.save(fig, "p1_03_dark_stores")

# %% [markdown]
# ## 5. When do we actually know about promotions?
#
# The promotion flag is blank for every sales line before April 2014. Blank means
# "not recorded", so those years cannot tell us what a promotion does. Every
# promotion analysis in this project starts in April 2014.

# %%
promo = q(f"""
SELECT date_trunc('month', date)::DATE AS month,
       AVG(CASE WHEN onpromotion THEN 1.0 ELSE 0.0 END) FILTER (WHERE onpromotion IS NOT NULL) AS share_on_promo,
       AVG(CASE WHEN onpromotion IS NULL THEN 1.0 ELSE 0.0 END) AS share_blank
FROM {TRAIN} GROUP BY 1 ORDER BY 1
""")
promo["month"] = pd.to_datetime(promo["month"])
tracked = promo[promo.share_blank < 0.5]
recent = tracked.tail(13).head(12).share_on_promo.mean()
early = tracked.head(3).share_on_promo.mean()
f"early {early:.1%}, last 12 full months {recent:.1%}, peak {tracked.share_on_promo.max():.1%}"

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Promotions grew from {max(1, round(early * 100))}% to {recent:.0%} of sales in three years",
    "Share of sales flagged as on promotion, by month. Not recorded before April 2014.",
)
ax = fig.add_axes([0.08, 0.12, 0.89, top - 0.12])
ax.axvspan(promo.month.min(), tracked.month.min(), color="#ecebe5", lw=0)
ax.text(promo.month.min() + pd.Timedelta(days=30), 0.085, "Not recorded", fontsize=12, color=viz.INK_SOFT)
ax.plot(tracked.month, tracked.share_on_promo, color=viz.BLUE, lw=3)
ax.set_ylim(0, 0.18)
ax.set_yticks([0, 0.05, 0.10, 0.15], ["0%", "5%", "10%", "15%"])
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2013, 2018)], [str(y) for y in range(2013, 2018)])
viz.light_grid(ax)
viz.source(fig, "Source: promotion flag in the daily sales data.")
viz.save(fig, "p1_04_promotions")

# %% [markdown]
# ## 6. Which days are busy?
#
# Daily sales per reporting store, divided by that store's own 29 day average so
# growth and the monthly pulse do not hide the day to day pattern. Only the clean
# window from June 2015 is used. Christmas Day and New Year's Day are left out.

# %%
daily = q(f"""
SELECT date, SUM(GREATEST(unit_sales, 0)) AS units, COUNT(DISTINCT store_nbr) AS stores
FROM {TRAIN} WHERE date >= DATE '{CLEAN_FROM}' GROUP BY 1 ORDER BY 1
""")
daily["date"] = pd.to_datetime(daily["date"])
daily = daily.set_index("date")
daily["per_store"] = daily.units / daily.stores
closed = pd.to_datetime(q(f"SELECT date FROM {CLOSURES}")["date"])
full = daily["per_store"].reindex(pd.date_range(daily.index.min(), daily.index.max()))
trend = full.rolling(29, center=True, min_periods=15).mean()
daily["ratio"] = daily["per_store"] / trend.reindex(daily.index)
daily = daily[~daily.index.isin(closed)]
by_weekday = (daily.groupby(daily.index.dayofweek).ratio.mean() - 1) * 100
by_dom = (daily.groupby(daily.index.day).ratio.mean() - 1) * 100
by_weekday.round(0), by_dom.round(0).head(6)

# %%
names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "Weekends are the busiest days, Thursday the quietest",
    "Sales on each day of the week compared with an average day.",
)
ax = fig.add_axes([0.04, 0.12, 0.93, top - 0.12])
ax.bar(range(7), by_weekday.values, width=0.5, color=[viz.BLUE if i >= 5 else viz.CONTEXT for i in range(7)])
for i in (3, 5, 6):
    v = by_weekday.iloc[i]
    ax.text(i, v + (2.5 if v > 0 else -2.5), f"{'Up' if v > 0 else 'Down'} {abs(v):.0f}%",
            ha="center", va="bottom" if v > 0 else "top", fontsize=13, fontweight="bold")
ax.axhline(0, color=viz.AXIS, lw=1)
ax.text(-0.45, 2.0, "Average day", fontsize=10.5, color=viz.MUTED)
ax.set_xticks(range(7), names, fontsize=12.5)
ax.set_ylim(-28, 36)
viz.quiet_value_axis(ax)
viz.source(fig, "Source: daily sales, June 2015 to August 2017.")
viz.save(fig, "p1_05_weekdays")

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "The first days of the month are the busiest of the month",
    "Sales on each day of the month compared with an average day.",
)
ax = fig.add_axes([0.16, 0.14, 0.80, top - 0.14])
x, y = by_dom.index.values, by_dom.values
ax.axhline(0, color=viz.AXIS, lw=1)
ax.plot(x, y, color=viz.CONTEXT, lw=2.6)
ax.plot(x[:5], y[:5], color=viz.BLUE, lw=4)
ax.scatter([1], [y[0]], s=80, color=viz.BLUE, zorder=3, edgecolor=viz.SURFACE, linewidth=2)
ax.text(1.8, y[0] + 1.5, f"Day 1: {y[0]:.0f}% above an average day", fontsize=12.5, fontweight="bold", va="center")
ax.text(8.0, 14, "Pay cycle: spending runs on\nfrom the end of the month", fontsize=11.5, color=viz.INK_SOFT, va="center")
ax.set_ylim(-14, 30)
ax.set_yticks([-10, 0, 10, 20], ["10% below", "Average day", "10% above", "20% above"])
ax.set_xticks([1, 5, 10, 15, 20, 25, 31])
ax.set_xlabel("Day of the month", fontsize=11.5, color=viz.INK_SOFT)
viz.light_grid(ax)
viz.source(fig, "Source: daily sales, June 2015 to August 2017.")
viz.save(fig, "p1_06_month_cycle")

# %% [markdown]
# ## 7. What does a year look like?
#
# Seasonality is measured on a fixed set of store and item pairs with an unbroken run
# of usable weeks, so the mix of products does not change from one week to the next.
# Otherwise a new item or a data gap would show up as seasonal movement. Two sets
# are used: three years (2014 to 2016) for the weekly pattern, and two years (June
# 2015 to May 2017) for categories and regions, which also brings in produce and the
# other items that only became reliable in 2015.

# %%
W3_START, W3_END = "2014-01-06", "2016-12-26"
W2_START, W2_END = CLEAN_FROM, "2017-06-05"
n3 = len(pd.date_range(W3_START, W3_END, freq="7D"))
n2 = len(pd.date_range(W2_START, W2_END, freq="7D"))

for name, start_, end_, n in (("core3y", W3_START, W3_END, n3), ("core2y", W2_START, W2_END, n2)):
    con.execute(f"""
    CREATE OR REPLACE TABLE {name} AS
    SELECT d.week_start, d.store_nbr, d.item_nbr, d.units
    FROM {WEEKLY} d
    JOIN (SELECT store_nbr, item_nbr FROM {WEEKLY}
          WHERE week_start BETWEEN DATE '{start_}' AND DATE '{end_}'
          GROUP BY ALL HAVING COUNT(units) = {n}) c USING (store_nbr, item_nbr)
    WHERE d.week_start BETWEEN DATE '{start_}' AND DATE '{end_}'
    """)
q(f"""
SELECT 'three year set' AS fixed_set, COUNT(DISTINCT (store_nbr, item_nbr)) AS store_item_pairs, ROUND(SUM(units) / 1e6) AS million_units FROM core3y
UNION ALL
SELECT 'two year set', COUNT(DISTINCT (store_nbr, item_nbr)), ROUND(SUM(units) / 1e6) FROM core2y
""")

# %% [markdown]
# The weekly pattern is used for numbers, not for a chart. Three things to carry
# forward: how much busier the week that holds the 1st of the month is, how big
# the Christmas peak is, and how big the April 2016 earthquake shock was.

# %%
wk = q("SELECT week_start, AVG(units) AS units_per_pair FROM core3y GROUP BY 1 ORDER BY 1")
wk["week_start"] = pd.to_datetime(wk["week_start"])
wk["year"] = wk.week_start.dt.year
wk["index"] = 100 * wk.units_per_pair / wk.groupby("year").units_per_pair.transform("mean")
wk["holds_first"] = (wk.week_start + pd.Timedelta(days=6)).dt.day <= 7
wk["woy"] = wk.week_start.dt.isocalendar().week.astype(int)
ref = wk[wk.year == 2015]
lift = ref[ref.holds_first]["index"].mean() - ref[~ref.holds_first]["index"].mean()
xmas = wk[(wk.woy.between(51, 52)) & (wk.year.isin([2014, 2015, 2016]))].groupby("year")["index"].max()
quake = wk[(wk.week_start >= "2016-04-11") & (wk.week_start <= "2016-04-25")]["index"].max()
print(f"Week holding the 1st runs {lift:.0f} index points above other weeks (2015).")
print(f"Christmas peak by year: {xmas.round(0).to_dict()}. April 2016 earthquake week: {quake:.0f}.")

# %% [markdown]
# ## 8. Which categories are seasonal?
#
# The big staples barely move. A few categories swing hard in December, which is
# where inventory risk sits. The weeks after the April 2016 earthquake are left out
# so one shock does not pose as a season.

# %%
QUAKE = ("2016-04-11", "2016-05-16")
fam = q(f"""
SELECT it.family, c.week_start, AVG(c.units) AS per_pair
FROM core2y c JOIN {ITEMS} it USING (item_nbr)
WHERE c.week_start NOT BETWEEN DATE '{QUAKE[0]}' AND DATE '{QUAKE[1]}'
GROUP BY ALL
""")
fam["week_start"] = pd.to_datetime(fam["week_start"])
fam["month"] = (fam.week_start + pd.Timedelta(days=3)).dt.month
by_month = fam.groupby(["family", "month"]).per_pair.mean().unstack()
seasonal = 100 * by_month.div(by_month.mean(axis=1), axis=0)
volume = q(f"SELECT it.family, SUM(c.units) AS units FROM core2y c JOIN {ITEMS} it USING (item_nbr) GROUP BY 1").set_index("family").units
seasonal.assign(units_m=(volume / 1e6).round(0)).sort_values("units_m", ascending=False).head(16).round(0)

# %%
staples = list(volume.sort_values(ascending=False).index[:8])
swingers = ["FROZEN FOODS", "LIQUOR,WINE,BEER", "GROCERY II"]
rows = staples + [s for s in swingers if s in seasonal.index and s not in staples]


def pretty(name: str) -> str:
    text = name.lower().replace("liquor,wine,beer", "liquor, wine, beer").replace("bread/bakery", "bread and bakery")
    text = text[0].upper() + text[1:]
    return text.replace("Grocery ii", "Grocery II").replace("Grocery i", "Grocery I")


december = (seasonal.loc[rows, 12] - 100).sort_values(ascending=True)
staple_swing = float(np.abs(seasonal.loc[staples].values - 100).max())
print(f"Largest monthly swing among the eight biggest categories: {staple_swing:.0f}% from normal.")

fig = viz.new_fig(9.5, 5.8)
top = viz.title_block(
    fig,
    "December hits a few categories hard",
    f"December sales compared with a normal month. The eight biggest categories stay within {np.ceil(staple_swing / 5) * 5:.0f}% all year.",
)
ax = fig.add_axes([0.22, 0.10, 0.72, top - 0.10])
swing_names = {pretty(s) for s in swingers}
colours = [viz.BLUE if pretty(n) in swing_names else viz.CONTEXT for n in december.index]
ax.barh(range(len(december)), december.values, height=0.55, color=colours)
ax.set_yticks(range(len(december)), [pretty(n) for n in december.index], fontsize=12)
for i, (name, v) in enumerate(december.items()):
    if pretty(name) in swing_names:
        ax.text(v + 4, i, f"{1 + v / 100:.1f} times a normal month", va="center", fontsize=12, fontweight="bold")
ax.axvline(0, color=viz.AXIS, lw=1)
ax.set_xlim(-30, 340)
ax.set_xticks([0, 100, 200], ["Normal month", "Double", "Triple"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, "Source: weekly sales history, June 2015 to May 2017. Earthquake weeks left out.")
viz.save(fig, "p1_07_december_categories")

# %% [markdown]
# ## 9. Is one national seasonal pattern enough?
#
# School and office supplies is a small category, and a useful warning. Ecuador's
# coast and highlands run different school calendars, and the store data shows it.

# %%
COAST = ["Guayas", "Los Rios", "El Oro", "Esmeraldas", "Manabi", "Santa Elena", "Santo Domingo de los Tsachilas"]
school = q(f"""
SELECT st.state, c.week_start, SUM(c.units) AS units
FROM core2y c JOIN {ITEMS} it USING (item_nbr) JOIN {STORES} st USING (store_nbr)
WHERE it.family = 'SCHOOL AND OFFICE SUPPLIES'
  AND c.week_start NOT BETWEEN DATE '{QUAKE[0]}' AND DATE '{QUAKE[1]}'
GROUP BY ALL
""")
school["week_start"] = pd.to_datetime(school["week_start"])
school["region"] = np.where(school.state.isin(COAST), "Coast", "Highlands")
school["month"] = (school.week_start + pd.Timedelta(days=3)).dt.month
by_region = school.groupby(["region", "week_start", "month"]).units.sum().reset_index()
monthly_avg = by_region.groupby(["region", "month"]).units.mean().unstack(0)
share = 100 * monthly_avg / monthly_avg.sum()
coast_peak = share["Coast"].loc[[4, 5]].sum()
high_peak = share["Highlands"].loc[[8, 9]].sum()
share.round(1)

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    "School supplies peak at different times on the coast and in the highlands",
    "Share of a year's school supply sales, by month.",
)
ax = fig.add_axes([0.07, 0.12, 0.90, top - 0.12])
ax.plot(share.index, share["Coast"], color=viz.ORANGE, lw=3)
ax.plot(share.index, share["Highlands"], color=viz.BLUE, lw=3)
ax.text(4, share["Coast"].max() + 2.0, f"Coast: {coast_peak:.0f}% of sales\nin April and May", ha="center", fontsize=12, fontweight="bold")
ax.text(8.5, share["Highlands"].max() + 2.0, f"Highlands: {high_peak:.0f}% of sales\nin August and September", ha="center", fontsize=12, fontweight="bold")
ax.set_ylim(0, 52)
ax.set_yticks([0, 20, 40], ["0%", "20%", "40%"])
ax.set_xticks(range(1, 13), MONTHS)
viz.light_grid(ax)
viz.source(fig, "Source: weekly sales history, June 2015 to May 2017. Coast means the seven coastal provinces.")
viz.save(fig, "p1_08_school_supplies")

# %% [markdown]
# For the forecasting phase this is the argument for forecasting at store level
# and rolling up, instead of forecasting nationally and splitting down. A national
# forecast of school supplies averages two seasons into one blurry one.

# %% [markdown]
# ## 10. What did the cleaning change?
#
# Every adjustment is logged so a planner can challenge it. Three things are done.
# Weeks when a store was dark are blanked. Weeks when items went missing from the
# data are blanked. And a week above 500 units that is also more than 20 times the
# item's normal busy week is capped at that normal level.

# %%
q(f"""
WITH total AS (SELECT SUM(units_raw) AS u FROM {WEEKLY})
SELECT 'Store dark or opening week, blanked' AS treatment,
       COUNT(*) AS store_item_weeks, ROUND(SUM(units_raw)) AS units_in_those_weeks,
       ROUND(100 * SUM(units_raw) / MAX(total.u), 2) AS pct_of_all_units
FROM {WEEKLY}, total WHERE store_week_status <> 'ok'
UNION ALL
SELECT 'Missing items, blanked', COUNT(*), ROUND(SUM(units_raw)), ROUND(100 * SUM(units_raw) / MAX(total.u), 2)
FROM {WEEKLY}, total WHERE store_week_status = 'ok' AND item_feed_gap
UNION ALL
SELECT 'One off spike, capped', COUNT(*), ROUND(SUM(units_raw - units)), ROUND(100 * SUM(units_raw - units) / MAX(total.u), 2)
FROM {WEEKLY}, total WHERE is_outlier AND units IS NOT NULL
""")

# %%
q(f"""
SELECT week_start, store_nbr, COUNT(*) AS items_capped, ROUND(SUM(units_raw - units)) AS units_removed
FROM {WEEKLY} WHERE is_outlier AND units IS NOT NULL
GROUP BY ALL HAVING COUNT(*) >= 4 ORDER BY units_removed DESC
""")
