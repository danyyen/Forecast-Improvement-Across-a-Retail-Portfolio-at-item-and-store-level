# %% [markdown]
# # Phase 2. Segmenting the range
#
# A demand planner cannot give 150,000 store and item series the same attention. The
# job of segmentation is to decide where human judgement is worth its cost, and which
# statistical method is worth testing for each kind of demand.
#
# There are two views. The item view is for the planner, who owns an item across the
# whole account. The series view is for the forecasting engine, where a series is one
# item in one store.
#
# Run `python -m src.segment` first. It builds the tables used here in about 20 seconds.
# The rules and thresholds are in `src/segment.py`, with the reason for each.

# %%
import duckdb
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from src import config, segment, viz

PROCESSED = config.PROCESSED.as_posix()
INTERIM = config.INTERIM.as_posix()
item = pd.read_parquet(config.PROCESSED / "segments_item.parquet")
series = pd.read_parquet(config.PROCESSED / "segments_series.parquet")
summary = segment.summaries(item, series)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

print(f"{len(item):,} items, {len(series):,} store and item series")
series.lifecycle.value_counts()

# %% [markdown]
# ## 1. What does demand look like?
#
# Before any thresholds, look at four real series. Each is one item in one store,
# 52 weeks of sales. They behave so differently that one forecasting method cannot
# be right for all of them, and that is the whole case for segmenting.
#
# The pattern comes from two numbers per series. How often does it sell (the average
# gap between selling weeks), and how even are the sale sizes when it does sell. The
# cut offs, 1.32 weeks and 0.49, are the Syntetos and Boylan values most planners use.

# %%
rng = np.random.default_rng(7)
examples = {}
established = series[(series.lifecycle == "established") & series.pattern.notna()]
for pattern in ["steady", "variable", "occasional", "lumpy"]:
    pool = established[established.pattern == pattern]
    # a typical series, not an extreme one: volume near the middle of its group
    mid = pool[(pool.mean_52 > pool.mean_52.quantile(0.4)) & (pool.mean_52 < pool.mean_52.quantile(0.6))]
    pick = mid.iloc[rng.integers(len(mid))]
    examples[pattern] = (int(pick.store_nbr), int(pick.item_nbr))
examples

# %%
con = duckdb.connect()
keys = ", ".join(f"({store}, {item_nbr})" for store, item_nbr in examples.values())
weekly = con.execute(f"""
    SELECT store_nbr, item_nbr, week_start, units
    FROM read_parquet('{PROCESSED}/weekly_demand.parquet')
    WHERE week_start BETWEEN DATE '{segment.LAST52_START:%Y-%m-%d}' AND DATE '{segment.LAST_WEEK:%Y-%m-%d}'
      AND (store_nbr, item_nbr) IN ({keys})
""").df()

# %%
descriptions = {
    "steady": "Sells every week, similar amounts",
    "variable": "Sells every week, amounts swing",
    "occasional": "Many weeks with no sales",
    "lumpy": "Many empty weeks, then big ones",
}
share_of_series = summary["pattern"].set_index("pattern").pct_of_series
fig = viz.new_fig(9.5, 5.8)
top = viz.title_block(
    fig,
    "Four kinds of demand, so one forecasting method cannot fit them all",
    "Weekly units for one real store and item of each kind, last 52 weeks.",
)
gs = fig.add_gridspec(2, 2, left=0.06, right=0.98, bottom=0.08, top=top - 0.07, hspace=0.75, wspace=0.18)
for k, (pattern, (store, item_nbr)) in enumerate(examples.items()):
    ax = fig.add_subplot(gs[k // 2, k % 2])
    d = weekly[(weekly.store_nbr == store) & (weekly.item_nbr == item_nbr)].sort_values("week_start")
    ax.plot(d.week_start, d.units, color=viz.BLUE, lw=2.2)
    ax.text(0, 1.20, pattern.capitalize(), transform=ax.transAxes, fontsize=14, fontweight="bold")
    ax.text(0, 1.06, f"{descriptions[pattern]}. {share_of_series[pattern]:.0f}% of series.", transform=ax.transAxes,
            fontsize=11, color=viz.INK_SOFT)
    ax.set_ylim(bottom=0)
    ax.set_xticks([])
    ax.tick_params(axis="y", labelsize=10)
    viz.light_grid(ax)
viz.source(fig, "Source: weekly sales history, August 2016 to August 2017. One typical series per kind.")
viz.save(fig, "p2_01_four_kinds_of_demand")

# %% [markdown]
# ## 2. How much of the range is each kind?
#
# This is a more settled picture than the textbook grocery tail. Most series sell
# nearly every week, and the occasional and lumpy kinds are common but small.

# %%
pattern_tbl = summary["pattern"].set_index("pattern").loc[["steady", "variable", "occasional", "lumpy"]]
pattern_tbl.round(1)

# %%
labels = {
    "steady": "Steady",
    "variable": "Variable",
    "occasional": "Occasional",
    "lumpy": "Lumpy",
}


def paired_bars(ax, names, share_a, share_b, label_a, label_b, fmt="{:.0f}%"):
    """Two bars per row. Grey for the first measure, blue for the one the message is about."""
    y = np.arange(len(names))
    ax.barh(y - 0.19, share_a, height=0.32, color=viz.CONTEXT, label=label_a)
    ax.barh(y + 0.19, share_b, height=0.32, color=viz.BLUE, label=label_b)
    for yi, a, b in zip(y, share_a, share_b):
        ax.text(a + 1.0, yi - 0.19, fmt.format(a), va="center", fontsize=11.5, color=viz.INK_SOFT)
        ax.text(b + 1.0, yi + 0.19, fmt.format(b), va="center", fontsize=11.5, fontweight="bold")
    ax.set_yticks(y, names, fontsize=12)
    ax.invert_yaxis()
    ax.set_xlim(0, max(max(share_a), max(share_b)) * 1.16)
    ax.get_xaxis().set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    ax.legend(loc="lower right", frameon=False, fontsize=11, handlelength=1.2)


steady = pattern_tbl.loc["steady"]
fig = viz.new_fig(9.5, 4.8)
top = viz.title_block(
    fig,
    f"{steady.pct_of_series:.0f}% of series sell steadily and carry {steady.pct_of_units:.0f}% of volume",
    "Share of store and item series, and share of units sold, by kind of demand. Last 52 weeks.",
)
ax = fig.add_axes([0.16, 0.07, 0.80, top - 0.07])
paired_bars(ax, [labels[p] for p in pattern_tbl.index], pattern_tbl.pct_of_series.values, pattern_tbl.pct_of_units.values,
            "Share of series", "Share of units")
viz.source(fig, "Source: weekly sales history. Series with at least 26 weeks of sales in the last year.")
viz.save(fig, "p2_02_demand_patterns")

# %% [markdown]
# What this means. The statistical engine in Phase 3 can use one family of methods for
# most of the volume. The occasional and lumpy kinds are 13% of series and 3% of units.
# They need intermittent demand methods and min max stocking rules, and nothing more.

# %% [markdown]
# ## 3. How concentrated is the volume?
#
# ABC ranks items by units sold in the last 52 weeks. A is the shortest list of items
# that reaches 80% of volume, B the next 15%, C the last 5%. The item that crosses a
# threshold goes in the higher class. With no prices in the data, the ranking is on
# units, which treats a bottle of water and a bottle of olive oil alike. That is a
# limit of the data and is stated in the report.

# %%
live = item[item.abc.notna()]
abc = live.groupby("abc").agg(items=("item_nbr", "size"), units=("run_rate_year", "sum"))
abc["pct_items"] = 100 * abc["items"] / abc["items"].sum()
abc["pct_units"] = 100 * abc.units / abc.units.sum()
abc.round(1)

# %%
fig = viz.new_fig(9.5, 4.2)
top = viz.title_block(
    fig,
    f"{abc.loc['A', 'pct_items']:.0f}% of items make {abc.loc['A', 'pct_units']:.0f}% of the volume",
    "Items grouped by last year's units. A reaches 80% of volume, B the next 15%, C the rest.",
)
ax = fig.add_axes([0.12, 0.10, 0.85, top - 0.10])
colours = {"A": viz.BLUE, "B": viz.CONTEXT, "C": "#dcdbd4"}
for row, (name, col) in enumerate([("Items", "pct_items"), ("Units sold", "pct_units")]):
    left = 0.0
    for cls in ["A", "B", "C"]:
        w = abc.loc[cls, col]
        ax.barh(row, w - 0.4, left=left + 0.2, height=0.5, color=colours[cls])
        text = f"{cls}  {w:.0f}%" if w >= 10 else f"{w:.0f}%"
        ax.text(left + w / 2, row, text, ha="center", va="center", fontsize=13, fontweight="bold",
                color="white" if cls == "A" else viz.INK)
        left += w
ax.set_yticks([0, 1], ["Items", "Units sold"], fontsize=13)
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.get_xaxis().set_visible(False)
for s in ("bottom",):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: weekly sales history, units sold in the 12 months to August 2017.")
viz.save(fig, "p2_03_concentration")

# %% [markdown]
# ## 4. How much of the volume is easy to forecast?
#
# XYZ looks at how much weekly demand swings around its average. X is steady, Y swings
# moderately, Z swings a lot. It is the coefficient of variation, with the usual cut
# offs at 0.5 and 1.0. Crossing it with ABC shows where importance and difficulty meet.

# %%
matrix = summary["abc_xyz"].pivot(index="abc", columns="xyz", values="pct_of_units").fillna(0)
counts = summary["abc_xyz"].pivot(index="abc", columns="xyz", values="items").fillna(0)
matrix.round(1)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"{matrix.loc['A', 'X']:.0f}% of volume is important and steady",
    "Share of units sold last year, by item importance and by how much weekly demand swings.",
)
ax = fig.add_axes([0.20, 0.10, 0.76, top - 0.16])
ax.set_xlim(0, 3)
ax.set_ylim(3, 0)
col_names = {"X": "Steady", "Y": "Swingy", "Z": "Erratic"}
row_names = {"A": "A items", "B": "B items", "C": "C items"}
for r, cls in enumerate(["A", "B", "C"]):
    for c, var in enumerate(["X", "Y", "Z"]):
        v, n = matrix.loc[cls, var], int(counts.loc[cls, var])
        hot = cls == "A" and var == "X"
        ax.add_patch(Rectangle((c + 0.04, r + 0.05), 0.92, 0.90, color=viz.BLUE if hot else "#ecebe5", lw=0))
        ax.text(c + 0.5, r + 0.43, f"{v:.0f}%" if v >= 1 else "under 1%", ha="center", va="center",
                fontsize=24 if hot else 20, fontweight="bold", color="white" if hot else viz.INK)
        ax.text(c + 0.5, r + 0.76, f"{n:,} items", ha="center", va="center", fontsize=11,
                color="white" if hot else viz.INK_SOFT)
ax.set_xticks([0.5, 1.5, 2.5], [col_names[v] for v in "XYZ"], fontsize=13)
ax.set_yticks([0.5, 1.5, 2.5], [row_names[c] for c in "ABC"], fontsize=13)
ax.xaxis.tick_top()
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
viz.source(fig, "Source: weekly sales history. Steady means weekly demand varies by up to 50% around its average, erratic by more than 100%.")
viz.save(fig, "p2_04_importance_by_variability")

# %% [markdown]
# ## 5. Which items need a planner?
#
# Planners own items, not store series. The treatment rules, first match wins.
#
# * No store still sells it: **Retire review**.
# * Fewer than 26 weeks on the range: **New item watch**.
# * An A item that is not steady (Y or Z), or heavily promoted (30% or more of selling
#   days), or strongly seasonal: **Planner owned**.
# * Any other A or B item: **Automated, exceptions reviewed**.
# * Everything else: **Fully automated**.

# %%
treat = summary["treatment"].set_index("treatment")
order = ["Planner owned", "Automated, exceptions reviewed", "Fully automated", "New item watch", "Retire review"]
treat = treat.loc[order]
treat.round(1)

# %%
owned = treat.loc["Planner owned"]
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"Planners own {owned.pct_of_items:.0f}% of items, which carry {owned.pct_of_units:.0f}% of volume",
    "Share of items and share of last year's units, by planning treatment.",
)
ax = fig.add_axes([0.31, 0.07, 0.66, top - 0.07])
paired_bars(ax, [t.replace(", ", ",\n") if "," in t else t for t in treat.index], treat.pct_of_items.values,
            treat.pct_of_units.values, "Share of items", "Share of units")
viz.source(fig, "Source: segmentation of 4,035 items. Rules are listed in the decision log.")
viz.save(fig, "p2_05_planner_treatment")

# %%
# The planner owned list, biggest first. This is the list a planning team would start with.
planner_list = item[item.treatment == "Planner owned"].sort_values("run_rate_year", ascending=False)
planner_list[["item_nbr", "family", "run_rate_year", "xyz", "promo_class", "seasonal_class", "perishable"]].head(10).round(0)

# %% [markdown]
# ## 6. Which items have a real season?
#
# A season counts only when the monthly shape repeats in both of the last two years and
# is big enough to matter. A weekly decomposition was tried first and rejected. With
# two years of clean data it fits almost any pattern, and it called 99% of items
# seasonal. The check used here asks the practical question instead.

# %%
judged = item[item.seasonal_class != "unknown"]
print(judged.seasonal_class.value_counts().to_dict(), f"of {len(judged):,} items with enough history")
strong = item[item.seasonal_class == "strong"]
peak = strong.peak_month.value_counts().reindex(range(1, 13), fill_value=0)
peak.to_dict()

# %%
dec_share = peak.loc[12] / peak.sum()
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Few items have a repeating season, and {dec_share:.0%} of them peak in December",
    "Items with a monthly pattern that repeated in both of the last two years, by peak month.",
)
ax = fig.add_axes([0.04, 0.12, 0.93, top - 0.12])
ax.bar(range(1, 13), peak.values, width=0.55, color=[viz.BLUE if m == 12 else viz.CONTEXT for m in range(1, 13)])
ax.text(12, peak.loc[12] + 4, f"{peak.loc[12]} items", ha="center", fontsize=13, fontweight="bold")
for m in range(1, 12):
    ax.text(m, peak.loc[m] + 2, f"{peak.loc[m]}", ha="center", fontsize=11, color="#555555")
ax.set_xticks(range(1, 13), MONTHS, fontsize=12)
ax.set_ylim(0, peak.max() * 1.15)
viz.quiet_value_axis(ax)
viz.source(fig, f"Source: weekly sales history, June 2015 to May 2017. {len(strong)} of the {len(judged):,} items with two clean years.")
viz.save(fig, "p2_06_seasonal_peak_months")

# %%
# Which categories hold the seasonal items?
by_family = strong.groupby("family").size().sort_values(ascending=False).head(6)
share_in_family = (strong.groupby("family").size() / judged.groupby("family").size()).dropna().sort_values(ascending=False)
by_family.to_dict(), share_in_family.head(6).round(2).to_dict()

# %% [markdown]
# ## 7. How are promotions used?
#
# Two things matter for planning. How much of the year an item is on promotion, and
# whether promotions run for weeks or are short deals. The flag is a daily one, and in
# the last year 12% of selling days were promoted.

# %%
exposure = series[series.lifecycle == "established"].promo_class.value_counts(normalize=True).reindex(
    ["none", "light", "moderate", "heavy"]) * 100
style = series[series.promo_style != "none"].promo_style.value_counts(normalize=True) * 100
print("Share of series by promotion exposure (none, under 10%, 10 to 30%, over 30% of selling days):")
print(exposure.round(1).to_dict())
print(f"Among series with any promotion, {style.get('sustained', 0):.0f}% promote mostly in runs of 7 days or more, "
      f"and {style.get('short deals', 0):.0f}% mostly in short deals.")

# %%
con = duckdb.connect()
by_day = con.execute(f"""
    SELECT dayofweek(date) AS dow, AVG(CASE WHEN onpromotion THEN 1.0 ELSE 0.0 END) * 100 AS pct_promoted
    FROM read_parquet('{INTERIM}/train.parquet')
    WHERE date BETWEEN DATE '{segment.LAST52_START:%Y-%m-%d}' AND DATE '{segment.LAST52_END_DAY:%Y-%m-%d}'
    GROUP BY 1 ORDER BY 1
""").df().set_index("dow").pct_promoted
by_day = by_day.reindex([1, 2, 3, 4, 5, 6, 0])           # Monday first
by_day.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
by_day.round(1).to_dict()

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "Promotions cluster on Wednesdays and Fridays",
    "Share of sales lines flagged as on promotion, by day of the week, last 52 weeks.",
)
ax = fig.add_axes([0.04, 0.12, 0.93, top - 0.12])
ax.bar(range(7), by_day.values, width=0.5, color=[viz.BLUE if d in ("Wed", "Fri") else viz.CONTEXT for d in by_day.index])
for i, d in enumerate(by_day.index):
    if d in ("Wed", "Fri"):
        ax.text(i, by_day[d] + 0.5, f"{by_day[d]:.0f}%", ha="center", fontsize=13, fontweight="bold")
ax.set_xticks(range(7), list(by_day.index), fontsize=12.5)
ax.set_ylim(0, by_day.max() * 1.18)
viz.quiet_value_axis(ax)
viz.source(fig, "Source: daily sales lines, August 2016 to August 2017.")
viz.save(fig, "p2_07_promotions_by_weekday")

# %% [markdown]
# A first look at what promotion does, before any adjustment. Phase 4 measures uplift
# properly, because promotions are not scheduled at random. They sit in busy periods
# and on items that already sell well, and a raw comparison flatters them.

# %%
raw = con.execute(f"""
WITH w AS (
    SELECT store_nbr, item_nbr, units, promo_days
    FROM read_parquet('{PROCESSED}/weekly_demand.parquet')
    WHERE week_start BETWEEN DATE '{segment.LAST52_START:%Y-%m-%d}' AND DATE '{segment.LAST_WEEK:%Y-%m-%d}' AND units IS NOT NULL
),
a AS (
    SELECT store_nbr, item_nbr,
           AVG(units) FILTER (WHERE promo_days = 0) AS base_mean, COUNT(*) FILTER (WHERE promo_days = 0) AS n_base,
           AVG(units) FILTER (WHERE promo_days >= 4) AS promo_mean, COUNT(*) FILTER (WHERE promo_days >= 4) AS n_promo,
           AVG(units) FILTER (WHERE promo_days BETWEEN 1 AND 3) AS short_mean, COUNT(*) FILTER (WHERE promo_days BETWEEN 1 AND 3) AS n_short
    FROM w GROUP BY ALL
)
SELECT * FROM a WHERE base_mean > 0 AND n_base >= 4
""").df()
long_runs = raw[raw.n_promo >= 4]
short_runs = raw[raw.n_short >= 4]
print(f"Weeks with 4 or more promoted days sell {np.median(long_runs.promo_mean / long_runs.base_mean):.1f} times a week with none "
      f"(median of {len(long_runs):,} series).")
print(f"Weeks with 1 to 3 promoted days sell {np.median(short_runs.short_mean / short_runs.base_mean):.1f} times a week with none "
      f"(median of {len(short_runs):,} series).")

# %% [markdown]
# ## 8. What goes to Phase 3?
#
# Each series carries a method group, and each item a treatment. The table below is the
# hand off: how many series fall into each group, and the starting methods the backtests
# will compare. The backtest decides the winner, not this table.

# %%
handoff = (series.groupby("method_group").agg(series=("item_nbr", "size"), units_52=("units_52", "sum"))
           .assign(pct_of_series=lambda d: 100 * d.series / d.series.sum(),
                   pct_of_units=lambda d: 100 * d.units_52 / d.units_52.sum())
           .join(pd.Series(segment.CANDIDATE_METHODS, name="starting_methods")).sort_values("series", ascending=False))
handoff[["series", "pct_of_series", "pct_of_units", "starting_methods"]].round(1)

# %%
# History depth decides which methods are even possible.
series[series.lifecycle != "dormant"].groupby("history").agg(series=("item_nbr", "size")).assign(
    pct=lambda d: (100 * d.series / d.series.sum()).round(1))
