# %% [markdown]
# # Data profile and scope
#
# Three questions that come up in every review of a forecasting project.
#
# 1. How clean is the data? Missing values, duplicates, outliers.
# 2. What exactly do we use? Dates, stores, items, series.
# 3. Which kind of series gets which forecast, and who owns the number?
#
# Every number comes from `python -m src.data_profile`, which writes plain CSV files to
# `outputs/profile`. Run that first if the folder is empty. The same files load straight
# into Power BI.

# %%
import json

import numpy as np
import pandas as pd

from src import config, data_profile, viz

PROFILE = config.OUTPUTS / "profile"
if not (PROFILE / "facts.json").exists():
    data_profile.build_all()


def load(name: str) -> pd.DataFrame:
    # "None" is a real answer in some tables, so only empty cells count as missing
    return pd.read_csv(PROFILE / f"{name}.csv", keep_default_na=False, na_values=[""])


facts_all = json.loads((PROFILE / "facts.json").read_text())
F = facts_all["facts"]
WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine"}

# %% [markdown]
# ## 1. The data at a glance
#
# Seven raw files. The sales file is the one that matters, and the rest describe stores,
# items, holidays, oil and customer traffic.

# %%
raw = load("raw_files")
raw[["file", "what_it_holds", "rows", "columns", "first_date", "last_date", "duplicate_rows", "missing_cells"]]

# %%
changed = load("what_we_changed")
changed_pct = changed.pct_of_units.sum()
capped_pct = changed.loc[changed.treatment.str.startswith("One off"), "pct_of_units"].iloc[0]

fig = viz.new_fig(11, 6.6)
top = viz.title_block(
    fig,
    f"{F['sales_lines'] / 1e6:.0f} million sales lines, no duplicates, and gaps we can explain",
    f"Daily sales for {F['stores']} stores and about 4,000 items, 1 January 2013 to 15 August 2017.",
    wrap=64, sub_wrap=106,
)
groups = [
    ("What we have", [
        (f"{F['sales_lines'] / 1e6:.1f}M", "daily sales lines"),
        (f"{F['stores']}", f"stores in {F['states']} states"),
        (f"{F['items_sold']:,}", f"items in {F['families']} categories"),
        (f"{F['gross_units'] / 1e9:.2f}B", "units sold in 4.6 years"),
    ]),
    ("How clean it is", [
        ("0", f"duplicate rows in {F['files']} files"),
        (f"{F['fields_with_missing_values']}", "fields with missing values, both explained"),
        (f"{F['weekly_blank_share']:.1%}", "of weekly rows blanked as unknown"),
        (f"{F['capped_weeks']}", f"extreme weeks capped, {capped_pct:.2f}% of units"),
    ]),
    ("What we forecast", [
        (f"{F['series_total']:,}", "store and item series in all"),
        (f"{F['series_forecast']:,}", "series with a forecast"),
        (f"{F['items_forecast']:,}", "items with a forecast"),
        (f"{F['clean_weeks']}", "weeks of clean history used"),
    ]),
]
viz.stat_tiles(fig, groups, top)
viz.source(fig, "Source: the seven raw files and the weekly history built from them.")
viz.save(fig, "dp_01_fact_sheet")

# %% [markdown]
# ## 2. Missing values, duplicates and outliers
#
# A scorecard in the usual data quality terms. Each row says what we found and what we
# did about it. "Clean" means nothing was found. "Explained" means the cause is known and
# the data is left as it is. "Fixed" means we changed the data and kept the original
# beside it.

# %%
missing = load("missing_by_column")
missing[missing.missing > 0]

# %% [markdown]
# Only two fields have missing values out of 30 columns across the seven files. The
# promotion flag is blank for 21.7 million lines, and every one of them is before April
# 2014, when the retailer was not recording it. Nothing is blank after that date.

# %%
card = load("quality_scorecard")
counts = card.verdict.value_counts()
headline = ("Seven quality checks: " + ", ".join(f"{WORDS[int(counts[v])].lower()} {v.lower()}"
                                                   for v in ["Clean", "Explained", "Fixed"] if v in counts))
fig = viz.table_figure(
    headline,
    "Clean means nothing found. Explained means the cause is known and the data is left alone. Fixed means we changed it and kept the original.",
    ["Check", "What we found", "What we did", "Verdict"],
    card[["check", "what_we_found", "what_we_did", "verdict"]].values.tolist(),
    widths=[2.0, 5.2, 3.6, 1.2], font=11.5, emphasis_col=3,
    source_text="Source: raw files and the weekly history. Details in outputs/profile/quality_scorecard.csv.",
)
viz.save(fig, "dp_02_quality_scorecard")

# %% [markdown]
# ### What the cleaning changed
#
# A fair question for any cleaning step is how much of the volume it touched.

# %%
changed

# %%
shown = changed.sort_values("pct_of_units", ascending=True).reset_index(drop=True)
fig = viz.new_fig(9.5, 4.9)
top = viz.title_block(
    fig,
    f"Cleaning touched {changed_pct:.1f}% of units, mostly missing items",
    "Share of all units sold that sit in a week we blanked, capped or set aside.",
)
ax = fig.add_axes([0.36, 0.10, 0.60, top - 0.10])
colours = [viz.BLUE if i == len(shown) - 1 else viz.CONTEXT for i in range(len(shown))]
ax.barh(range(len(shown)), shown.pct_of_units, height=0.5, color=colours)
for i, r in shown.iterrows():
    ax.text(r.pct_of_units + 0.02, i + 0.12, f"{r.pct_of_units:.2f}%", va="center", fontsize=13.5, fontweight="bold")
    ax.text(r.pct_of_units + 0.02, i - 0.17, f"{r.store_item_weeks:,.0f} store item weeks", va="center", fontsize=10.5, color=viz.INK_SOFT)
ax.set_yticks(range(len(shown)), shown.treatment.str.replace(", ", "\n", n=1), fontsize=11.5)
ax.set_xlim(0, 1.15)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: weekly history. Original numbers are kept beside every adjusted one.")
viz.save(fig, "dp_03_what_we_changed")

# %% [markdown]
# ### Descriptive statistics
#
# The usual table for each measure: how many values, how many missing, the average and
# the spread. The gap between the median and the maximum is the point. A typical daily
# sales line is 4 units. The largest is 89,440.

# %%
load("descriptive_statistics").round(2)

# %% [markdown]
# ## 3. How big are the series?
#
# A series is one item in one store. Most are small, and a few are large.

# %%
bands = load("series_size_bands")
bands

# %%
small = bands.iloc[:3]
big = bands.iloc[-1]
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"Half the series sell under 20 units a week, and {big.pct_of_series:.0f}% of series carry {big.pct_of_units:.0f}% of the units",
    "Established series (145,220), by average units sold per week over the last 52 weeks.",
)
ax = fig.add_axes([0.04, 0.17, 0.93, top - 0.17])
x = np.arange(len(bands))
w = 0.30
ax.bar(x - w / 2, bands.pct_of_series, width=w, color=viz.CONTEXT, label="Share of series")
ax.bar(x + w / 2, bands.pct_of_units, width=w, color=viz.BLUE, label="Share of units")
for i, r in bands.iterrows():
    ax.text(i - w / 2, r.pct_of_series + 0.8, f"{r.pct_of_series:.0f}%", ha="center", fontsize=11.5, color=viz.INK_SOFT)
    ax.text(i + w / 2, r.pct_of_units + 0.8, f"{r.pct_of_units:.0f}%", ha="center", fontsize=11.5, fontweight="bold")
ax.set_xticks(x, bands.band, fontsize=12)
ax.set_xlabel("Average units sold per week", fontsize=11.5, color=viz.INK_SOFT)
ax.set_ylim(0, 52)
viz.quiet_value_axis(ax)
ax.legend(loc="upper left", frameon=False, fontsize=12)
viz.source(fig, "Source: segmentation, last 52 weeks to 7 August 2017.")
viz.save(fig, "dp_04_series_sizes")

# %% [markdown]
# ## 4. Which dates, which stores, which items
#
# Dates first, because every later number depends on them.

# %%
dates = load("date_ranges")
dates[["step", "note", "start", "end", "weeks"]].round(0)

# %%
dates["start"] = pd.to_datetime(dates["start"])
dates["end"] = pd.to_datetime(dates["end"])
origins = pd.to_datetime(dates.loc[dates.step.str.startswith("Test"), "test_dates"].iloc[0].split(", "))
clean_weeks = int(dates.loc[dates.step.str.startswith("Clean"), "weeks"].iloc[0])
colour = {"history": viz.CONTEXT, "used": viz.BLUE, "forecast": viz.ORANGE}

fig = viz.new_fig(10.5, 5.6)
top = viz.title_block(
    fig,
    f"Every model learns from {clean_weeks} weeks of clean history",
    "Date ranges used to segment the range (Phase 2) and to forecast it (Phase 3). History ends with the week of 7 August 2017.",
    wrap=60, sub_wrap=100,
)
ax = fig.add_axes([0.27, 0.10, 0.70, top - 0.10])
for i, r in dates.iterrows():
    ax.barh(i, (r.end - r.start).days, left=r.start, height=0.36, color=colour[r.kind])
    label = f"{r.start:%b %Y} to {r.end:%b %Y}"
    if r.kind == "forecast":
        ax.text(r.start - pd.Timedelta(days=14), i, label, va="center", ha="right", fontsize=10.5, color=viz.INK_SOFT)
    else:
        ax.text(r.end + pd.Timedelta(days=14), i, label, va="center", fontsize=10.5, color=viz.INK_SOFT)
test_row = int(dates.index[dates.step.str.startswith("Test")][0])
ax.scatter(origins, [test_row] * len(origins), s=22, color="white", edgecolor=viz.INK, linewidth=1.1, zorder=3)
ax.text(origins[0] - pd.Timedelta(days=30), test_row, "8 test dates, each looking 12 weeks ahead", fontsize=10.5,
        color=viz.INK_SOFT, ha="right", va="center")
ax.set_yticks(range(len(dates)), dates.step, fontsize=12)
ax.invert_yaxis()
ax.set_xlim(pd.Timestamp("2013-01-01"), pd.Timestamp("2018-09-30"))
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2013, 2019)], [str(y) for y in range(2013, 2019)])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, "Source: sales history, segmentation and backtest settings. Grey is history, blue is used, orange is the forecast.")
viz.save(fig, "dp_05_dates_used")

# %% [markdown]
# ### Stores, items and series

# %%
stores = load("stores_by_type")
fam = load("range_by_family")
pd.DataFrame({
    "measure": ["Stores", "States", "Items that sold", "Categories", "Perishable share of items",
                "Store and item series in all", "Series still selling", "Series with a forecast", "Items with a forecast"],
    "value": [F["stores"], F["states"], F["items_sold"], F["families"], f"{F['perishable_share']:.0%}",
              F["series_total"], F["series_active"], F["series_forecast"], F["items_forecast"]],
})

# %%
stores

# %%
fam.head(10)

# %% [markdown]
# ## 5. Where do the 174,595 series go?
#
# Not every series can be forecast, and the reason matters. A series that stopped selling
# needs a retire review. A series with many blank weeks needs a look at the store. A very
# new series needs time.

# %%
out = load("series_outcomes")
out

# %%
shown = out.copy()
full_share = shown.loc[shown.outcome == "full", "pct_of_series"].iloc[0]
full_units = shown.loc[shown.outcome == "full", "pct_of_units"].iloc[0]
in_ten = WORDS.get(int(round(full_share / 10)), str(round(full_share / 10)))

fig = viz.new_fig(10.5, 5.2)
top = viz.title_block(
    fig,
    f"{in_ten} in ten series get the full forecast, and they carry {full_units:.0f}% of the units",
    f"All {F['series_total']:,} store and item series, by what the forecast does with them.",
    wrap=60, sub_wrap=100,
)
ax = fig.add_axes([0.34, 0.08, 0.62, top - 0.08])
n = len(shown)
ax.barh(range(n), shown.series, height=0.5,
        color=[viz.BLUE if o in ("full", "flat") else viz.CONTEXT for o in shown.outcome])
for i, r in shown.iterrows():
    ax.text(r.series + 2500, i - 0.10, f"{r.series:,.0f}", va="center", fontsize=13.5, fontweight="bold")
    share = f"{r.pct_of_series:.1f}%" if r.pct_of_series < 1 else f"{r.pct_of_series:.0f}%"
    units = f"{r.pct_of_units:.2f}%" if r.pct_of_units < 0.1 else f"{r.pct_of_units:.0f}%"
    ax.text(r.series + 2500, i + 0.20, f"{share} of series, {units} of units", va="center", fontsize=10.5, color=viz.INK_SOFT)
ax.set_yticks(range(n), shown.label.str.replace(": ", ":\n", n=1), fontsize=11.5)
ax.invert_yaxis()
ax.set_xlim(0, 215000)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: segmentation and the forecast for the next 12 weeks. Blue series get a forecast.")
viz.save(fig, "dp_06_series_outcomes")

# %% [markdown]
# ## 6. Which kind of series gets which forecast
#
# Two segmentations work together. The kind of demand (steady, variable, occasional,
# lumpy) picks the forecast method. The planning treatment (from importance, variability,
# promotion and season) decides who owns the number.
#
# The backtest picked the method for each kind of demand. One model won all four, so the
# production forecast uses it for all four. The table shows how it did against a simple
# average, and the rules cover what the model cannot do.

# %%
methods = load("method_by_segment")
backtest = load("backtest_by_kind")
backtest.round(3)

# %%
methods.drop(columns=["meaning", "what_the_planner_does", "method", "why_not_the_most_accurate"]).round(2)

# %%
names = {"steady": "Steady", "variable": "Variable", "occasional": "Occasional", "lumpy": "Lumpy",
         "flat": "New to the store", "tiny": "Under 4 weeks", "gaps": "Too many blank weeks", "stopped": "Stopped selling"}
order = ["steady", "variable", "occasional", "lumpy", "flat", "gaps", "tiny", "stopped"]
m = methods.set_index("kind").loc[order]
rows = []
for kind, r in m.iterrows():
    error = (f"{r.model_wape:.0%} against {r.benchmark_wape:.0%} for a simple average" if pd.notna(r.model_wape) else "Not tested")
    rows.append([names[kind], r.meaning, f"{r.series:,.0f} series, {r.pct_of_units:.0f}% of units", r.method, error,
                 r.what_the_planner_does])
note = backtest.loc[backtest.why_not_the_most_accurate.notna(), "why_not_the_most_accurate"]
foot = f"Error is the miss as a share of units sold, one item in one store. {note.iloc[0]}." if len(note) else ""
fig = viz.table_figure(
    "One model forecasts all four kinds of demand, and rules cover the rest",
    "Which kind of series gets which forecast, from the rolling backtest at eight past dates.",
    ["Kind of series", "What it looks like", "Series and share of units", "Forecast method", "Test error", "What the planner does"],
    rows, widths=[1.55, 2.1, 1.75, 2.35, 1.75, 3.1], font=11, source_text=foot,
)
viz.save(fig, "dp_07_method_by_demand")

# %% [markdown]
# ### Who owns the number
#
# The planning treatment from Phase 2 sits on top. It does not change the model. It
# changes how much a planner touches the result.

# %%
treat = load("planning_treatment")
treat[["treatment", "items", "pct_of_items", "pct_of_units", "series"]].round(1)

# %%
rows = [[r.treatment, r.rule, f"{r['items']:,} ({r.pct_of_items:.0f}%)", f"{r.pct_of_units:.0f}%", r.what_happens]
        for _, r in treat.iterrows()]
fig = viz.table_figure(
    "The planning treatment decides who owns the number",
    "The model that produces the forecast is the same. The treatment sets how much a planner touches it.",
    ["Treatment", "Which items", "Items", "Units", "What happens to the forecast"],
    rows, widths=[2.2, 3.3, 1.2, 0.9, 4.9], font=11.5, emphasis_col=None,
    source_text="Source: segmentation at 7 August 2017. Items are counted across the whole account.",
)
viz.save(fig, "dp_08_planning_treatment")

# %% [markdown]
# ### The two views together
#
# Series counts, with the planning treatment of the item down the side and where the
# series ended up across the top. Planner owned items carry the most variable and lumpy
# series, which is why a planner owns them.

# %%
load("treatment_by_outcome")
