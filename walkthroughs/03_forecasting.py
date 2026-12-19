# %% [markdown]
# # Phase 3. Forecasting: simple rules first, then machine learning
#
# The question for this phase is easy to state. How far ahead can we see, how wrong
# will we be, and does a more complicated method earn its cost?
#
# The method is a ladder. Start with rules a planner could explain in a sentence.
# Add statistical models. Only then bring in machine learning, and measure what it
# adds on top of the best simple rule, on exactly the same series and dates.
#
# How the test works. Pick eight dates in the past, four weeks apart. At each date,
# pretend it is that day: the forecast may use only what was known then. Forecast the
# next 12 weeks, then score the forecast against what really happened. Repeat for
# every date and every method.
#
# Run `python -m src.backtest simple`, `stats`, `ml` and `heavy` first. They take about
# an hour in total, and the results are saved in `data/processed/backtest`.

# %%
import numpy as np
import pandas as pd

from src import config, forecast_data as fd, intervals, metrics, viz
from src.backtest_analysis import Results, calibrate_ranges, champion_forecast, choose_champions, range_for

res = Results()
calendar, _ = fd.build_calendar(fd.CLEAN_FROM, fd.LAST_WEEK + pd.Timedelta(weeks=12))
s = res.sample
print(f"{len(s['rows']):,} store and item series from {len(np.unique(s['item_nbr']))} items, "
      f"{s['actual'].shape[1]} forecast dates, {s['actual'].shape[2]} weeks ahead each")
print(f"{int(res.scored.sum()):,} forecast weeks scored per method")
print("methods:", ", ".join(res.forecasts))

LABEL = {
    "naive": "Next week = last week", "ma4": "Average of last 4 weeks", "ma13": "Average of last 13 weeks",
    "seasonal_naive": "Same week last year", "seasonal_aligned": "Same week last year, pay cycle matched",
    "ma13_calendar": "13 week average with calendar adjustment", "ses": "Simple exponential smoothing",
    "ets": "Exponential smoothing with trend (ETS)", "theta": "Theta", "croston": "Croston", "sba": "Croston SBA",
    "tsb": "TSB", "adida": "ADIDA", "imapa": "IMAPA", "lgbm_history": "Machine learning, history only",
    "lgbm_calendar": "Machine learning, plus calendar", "lgbm_promotion": "Machine learning, plus promotions",
    "xgb_promotion": "XGBoost, plus promotions",
}
SIMPLE = ["naive", "ma4", "ma13", "seasonal_naive", "seasonal_aligned", "ma13_calendar"]
STATISTICAL = ["ses", "ets", "theta"]
INTERMITTENT = ["croston", "sba", "tsb", "adida", "imapa"]
ML = [m for m in ["lgbm_history", "lgbm_calendar", "lgbm_promotion", "xgb_promotion"] if m in res.forecasts]

# %% [markdown]
# ## How accuracy is measured
#
# **WAPE** is the total miss in units as a share of the total units sold. A WAPE of 30%
# means that, added up over items and weeks, the forecast was off by 30 units for every
# 100 sold. Big sellers count for more, because they matter more.
#
# **Bias** says which way the forecast leans. Positive means too high, which builds
# stock. Negative means too low, which builds stockouts. A forecast can have a decent
# WAPE and still lean the same way every week.
#
# Every number below is for one item in one store for one week unless it says
# otherwise. Store level is the hardest level there is. Section 6 shows what happens
# when the stores are added up.

# %% [markdown]
# ## 1. The simple rules
#
# * **Next week looks like last week.** The laziest forecast, and the one every other
#   method has to beat.
# * **Average of the last 4 weeks, or the last 13.** Smooths out the noise in any one week.
# * **Same week last year.** The usual planner's instinct for seasonal items.
# * **Same week last year, matched to the pay cycle.** The week that holds the 1st of the
#   month moves by a day or two each year, so this version picks the neighbouring week
#   that lines up better. A test of the Phase 1 idea.
# * **13 week average with calendar adjustment.** The recent average, with the pay cycle,
#   holidays and Christmas taken out of the history and put back for the weeks ahead.
#   Each adjustment is learned from the chain's own history and can be read as
#   "the first five days of the month run x% higher".

# %%
res.score(SIMPLE).round(3)

# %% [markdown]
# Two results are worth sitting with.
#
# First, a plain 13 week average beats "same week last year" by a wide margin. The
# reason is noise. A single week from last year carries that week's randomness into
# the forecast, so the forecast inherits last year's luck on top of this year's. An
# average of 13 weeks cancels most of that.
#
# Second, matching the pay cycle changed very little. Look at how rarely it picked a
# different week.

# %%
changed = np.nan_to_num(res.forecasts["seasonal_naive"]) != np.nan_to_num(res.forecasts["seasonal_aligned"])
print(f"The pay cycle match picked a different week for {changed[res.scored].mean():.0%} of forecasts.")

# %% [markdown]
# ## 2. Statistical models
#
# These are the methods a forecasting package offers. Each one fits itself to every
# series separately.
#
# * **Simple exponential smoothing.** An average that listens more to recent weeks.
# * **ETS.** The same idea, and it also decides by itself whether a trend or a damped
#   trend is worth including.
# * **Theta.** Splits the history into a long term line and a short term wiggle and
#   forecasts them separately. Won an international forecasting competition.
# * **Croston, SBA, TSB, ADIDA, IMAPA.** Built for items that sell in fits and starts.
#   They forecast how often a sale happens and how big it is, separately.

# %%
everything = SIMPLE + STATISTICAL + INTERMITTENT
res.score(everything).round(3)

# %%
shown = ["naive", "seasonal_naive", "ma4", "ma13", "ma13_calendar", "ses", "ets", "theta", "croston"]
tbl = res.score(shown).set_index("method").wape.sort_values()
gap_to_best = tbl["ma13_calendar"] - tbl.min()

fig = viz.new_fig(9.5, 5.6)
top = viz.title_block(
    fig,
    "Statistical models do no better than a plain average, and last year's week does worse",
    "Forecast error (WAPE) for one item in one store, 12 weeks ahead. Lower is better.",
)
ax = fig.add_axes([0.36, 0.08, 0.60, top - 0.08])
highlight = "ma13_calendar"
ax.barh(range(len(tbl)), tbl.values * 100, height=0.55,
        color=[viz.BLUE if m == highlight else viz.CONTEXT for m in tbl.index])
ax.set_yticks(range(len(tbl)), [LABEL[m].replace(" with calendar adjustment", "\nwith calendar adjustment") for m in tbl.index], fontsize=11.5)
ax.invert_yaxis()
for i, (m, v) in enumerate(tbl.items()):
    ax.text(v * 100 + 0.6, i, f"{v:.1%}", va="center", fontsize=12, fontweight="bold" if m in (highlight, "seasonal_naive") else "normal")
ax.set_xlim(0, tbl.max() * 100 * 1.15)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest, 8 forecast dates, 25,000 store and item series. Volume weighted.")
viz.save(fig, "p3_01_method_ladder")

# %% [markdown]
# What this means. The error at store level is dominated by chance. How many units of
# one product one store sells in one week is mostly luck, and no method can predict luck.
# A better algorithm cannot remove it. It can only avoid adding more noise of its own.
# That is why the smoothing models cluster together, and why the one that extrapolates a
# trend (ETS) does worse than a plain average. It chases the noise.

# %%
# How error grows as we look further ahead.
hz = res.by_horizon(["ma13_calendar", "ets", "seasonal_naive"] + ML).pivot(index="horizon", columns="method", values="wape")
hz.loc[[1, 4, 8, 12]].round(3)

# %% [markdown]
# ## 3. Does the kind of demand matter?
#
# It matters more than the method. Series are labelled steady, variable, occasional or
# lumpy from the 52 weeks before each forecast date, using only what was known then.

# %%
kinds = res.by_pattern(["ma13_calendar", "ma13", "croston", "tsb", "ets", "seasonal_naive"] + ML)
kinds.pivot(index="method", columns="pattern", values="wape")[["steady", "variable", "occasional", "lumpy"]].round(3)

# %%
kinds.drop_duplicates("pattern").set_index("pattern").share_of_units.round(3)

# %% [markdown]
# The weekly forecast for lumpy series misses by about as many units as are sold. That
# is a statement about the data, not about the methods. A product that sells in a few
# big orders a year cannot be forecast one store at a time one week at a time. It needs
# a stocking rule (a minimum and a maximum) and a forecast at item level.

# %% [markdown]
# ## 4. Machine learning, added in steps
#
# Machine learning here means one model that learns from all series at once. It sees the
# recent history of each series, the same weeks last year, the store and the category,
# and learns patterns that no single series has enough data to show.
#
# It is added in three steps so we can see where any gain comes from.
#
# * **History only.** Recent sales, last year's weeks, store and item descriptors.
# * **Plus calendar.** Paydays, holidays, Christmas, closure days.
# * **Plus promotions.** The promotion plan, known two weeks ahead.
#
# Nothing after the forecast date is visible to it. A test scrambles every later sales
# value and promotion flag and checks that no input changes.

# %%
ladder_ml = ["ma13_calendar"] + ML
res.score(ladder_ml).round(3)

# %%
steps = ["ma13_calendar", "lgbm_history", "lgbm_calendar", "lgbm_promotion"]
steps = [m for m in steps if m in res.forecasts]
step_tbl = res.score(steps).set_index("method").wape.reindex(steps)
shown_pct = (step_tbl * 100).round(1)            # the numbers printed on the bars
gains = -shown_pct.diff().dropna()
source_of_gain = {"lgbm_history": "learning from all series at once", "lgbm_calendar": "knowing the calendar",
                  "lgbm_promotion": "knowing the promotion plan"}
biggest = gains.idxmax()
total_gain = shown_pct.iloc[0] - shown_pct.iloc[-1]

fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"Machine learning cuts the error by {total_gain:.1f} points, mostly by {source_of_gain[biggest]}",
    "Forecast error (WAPE) for one item in one store, 12 weeks ahead. Each bar adds one thing.",
)
ax = fig.add_axes([0.04, 0.17, 0.93, top - 0.17])
step_names = {"ma13_calendar": "Best simple rule\ncalendar adjusted\n13 week average", "lgbm_history": "Machine learning\nhistory only",
              "lgbm_calendar": "Plus the\ncalendar", "lgbm_promotion": "Plus the\npromotion plan"}
colours = [viz.CONTEXT] + [viz.BLUE] * (len(steps) - 1)
ax.bar(range(len(steps)), step_tbl.values * 100, width=0.5, color=colours)
for i, v in enumerate(step_tbl.values):
    ax.text(i, v * 100 + 0.6, f"{v:.1%}", ha="center", fontsize=14, fontweight="bold")
    if i > 0:
        ax.text(i, v * 100 / 2, f"{shown_pct.iloc[i - 1] - shown_pct.iloc[i]:.1f} points\nbetter", ha="center", va="center",
                fontsize=11.5, color="white", fontweight="bold")
ax.set_xticks(range(len(steps)), [step_names[m] for m in steps], fontsize=11.5)
ax.set_ylim(0, step_tbl.max() * 100 * 1.15)
viz.quiet_value_axis(ax)
viz.source(fig, "Source: rolling backtest, same series and dates for every bar. LightGBM, trained only on weeks before each forecast date.")
viz.save(fig, "p3_02_ml_steps")

# %%
# What drives the machine learning forecast, in plain terms.
PLAIN = {"family_code": "Product category", "week_of_year": "Time of year", "mean26": "Average of the last 26 weeks",
         "weeks_to_christmas": "Weeks to Christmas", "ly_level13": "Level around the same weeks last year",
         "cluster": "Store group", "weeks_of_history": "How long the item has sold", "store_type_code": "Store type",
         "ly_season_ratio": "Last year's seasonal lift", "mean8": "Average of the last 8 weeks"}
imp = pd.read_csv(config.PROCESSED / "backtest" / "feature_importance.csv")
imp["share"] = imp.gain / imp.gain.sum()
imp.assign(plain=imp.feature.map(PLAIN)).head(10).round(3)

# %% [markdown]
# ## 5. How accuracy changes with distance, and where each method wins

# %%
hz = res.by_horizon(["ma13_calendar", "ets", "lgbm_promotion"]).pivot(index="horizon", columns="method", values="wape")
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    "Averages and machine learning hold up for 12 weeks, while trend smoothing fades",
    "Forecast error (WAPE) for one item in one store, by how many weeks ahead. Lower is better.",
)
ax = fig.add_axes([0.07, 0.17, 0.74, top - 0.17])
for m, col, lab, lw in [("lgbm_promotion", viz.BLUE, "Machine learning", 3), ("ma13_calendar", viz.ORANGE, "13 week average", 2.4),
                        ("ets", viz.CONTEXT, "Smoothing with\ntrend (ETS)", 2.4)]:
    ax.plot(hz.index, hz[m] * 100, color=col, lw=lw)
    ax.text(12.25, hz[m].iloc[-1] * 100, lab, va="center", fontsize=11.5, color=viz.INK)
ax.set_xlim(1, 12)
ax.set_ylim(20, 55)
ax.set_xticks(range(1, 13))
ax.set_xlabel("Weeks ahead", fontsize=11.5, color=viz.INK_SOFT)
ax.set_yticks([20, 30, 40, 50], ["20%", "30%", "40%", "50%"])
viz.light_grid(ax)
viz.source(fig, "Source: rolling backtest, 8 forecast dates. The wiggle is the calendar, as some weeks are simply harder.")
viz.save(fig, "p3_03_error_by_horizon")

# %%
best_simple, best_ml = "ma13_calendar", "lgbm_promotion"
week_types = res.by_week_type(["seasonal_naive", best_simple, best_ml], calendar)
week_types.pivot(index="week_type", columns="method", values="wape").round(3)

# %%
wt = week_types.pivot(index="week_type", columns="method", values="wape").loc[["Week with the 1st", "Other weeks", "Christmas week"]]
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    "Same week last year is the best rule in Christmas week and the worst in every other week",
    "Forecast error (WAPE) for one item in one store, by type of week. Lower is better.",
)
ax = fig.add_axes([0.04, 0.12, 0.93, top - 0.12])
width = 0.25
order = [("seasonal_naive", viz.CONTEXT, "Same week last year"), (best_simple, viz.ORANGE, "13 week average, calendar adjusted"),
         (best_ml, viz.BLUE, "Machine learning")]
for j, (m, col, lab) in enumerate(order):
    xs = np.arange(len(wt)) + (j - 1) * (width + 0.03)
    ax.bar(xs, wt[m].values * 100, width=width, color=col, label=lab)
    for x, v in zip(xs, wt[m].values):
        ax.text(x, v * 100 + 0.8, f"{v:.0%}", ha="center", fontsize=11)
ax.set_xticks(range(len(wt)), list(wt.index), fontsize=12)
ax.set_ylim(0, wt.to_numpy().max() * 100 * 1.25)
ax.legend(loc="upper left", frameon=False, fontsize=11)
viz.quiet_value_axis(ax)
viz.source(fig, "Source: rolling backtest. Christmas week is 2 of the 96 weeks scored, so read that group as a small sample.")
viz.save(fig, "p3_04_week_types")

# %% [markdown]
# ## 6. The kind of demand matters more than the method

# %%
kinds = res.by_pattern(["ma13_calendar", "croston", "lgbm_promotion"])
tbl_k = kinds.pivot(index="pattern", columns="method", values="wape").loc[["steady", "variable", "occasional", "lumpy"]]
share_k = kinds.drop_duplicates("pattern").set_index("pattern").share_of_units
pd.concat([tbl_k, share_k], axis=1).round(3)

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"Steady items miss by {tbl_k.loc['steady', 'lgbm_promotion']:.0%}, lumpy items by about as much as they sell",
    "Forecast error (WAPE) for one item in one store, by kind of demand. Lower is better.",
)
ax = fig.add_axes([0.30, 0.07, 0.66, top - 0.07])
names = [f"{k.capitalize()}\n{share_k[k]:.0%} of volume" for k in tbl_k.index]
y = np.arange(len(tbl_k))
ax.barh(y - 0.19, tbl_k["ma13_calendar"] * 100, height=0.32, color=viz.CONTEXT, label="13 week average")
ax.barh(y + 0.19, tbl_k["lgbm_promotion"] * 100, height=0.32, color=viz.BLUE, label="Machine learning")
for yi, a, b in zip(y, tbl_k["ma13_calendar"], tbl_k["lgbm_promotion"]):
    ax.text(a * 100 + 1.5, yi - 0.19, f"{a:.0%}", va="center", fontsize=11.5, color=viz.INK_SOFT)
    ax.text(b * 100 + 1.5, yi + 0.19, f"{b:.0%}", va="center", fontsize=11.5, fontweight="bold")
ax.set_yticks(y, names, fontsize=12)
ax.invert_yaxis()
ax.set_xlim(0, tbl_k.to_numpy().max() * 100 * 1.15)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
ax.legend(loc="upper right", frameon=False, fontsize=11, handlelength=1.2)
viz.source(fig, "Source: rolling backtest. Kind of demand judged from the 52 weeks before each forecast date.")
viz.save(fig, "p3_05_error_by_kind")

# %% [markdown]
# A lumpy product that sells in a few big orders a year cannot be forecast one store and
# one week at a time. The miss is about as large as the sales. These need a stocking rule
# (a minimum and a maximum) and a forecast at item level.

# %% [markdown]
# ## 7. Accuracy depends on the level you plan at
#
# A manufacturer plans an item across the whole account, and the stores average each
# other out. The same forecasts, added up over stores, are far more accurate.

# %%
level_models = ["seasonal_naive", best_simple, best_ml]
item_level = res.item_level(level_models).set_index("method").wape
store_level = res.score(level_models).set_index("method").wape
pd.DataFrame({"one item in one store": store_level, "one item, all stores": item_level}).round(3)

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"Adding up the stores cuts the error from {store_level[best_ml]:.0%} to {item_level[best_ml]:.0%}",
    "Same forecast, scored two ways. Misses in different stores cancel out when added up. Error is WAPE, lower is better.",
)
ax = fig.add_axes([0.28, 0.10, 0.66, top - 0.10])
names = ["One item in one store", "One item, all stores added up"]
vals = [store_level[best_ml] * 100, item_level[best_ml] * 100]
ax.barh([0, 1], vals, height=0.45, color=[viz.CONTEXT, viz.BLUE])
for i, v in enumerate(vals):
    ax.text(v + 0.8, i, f"{v:.0f}%", va="center", fontsize=15, fontweight="bold")
ax.text(0.0, 0.5, "Example: store A is forecast 6 and sells 4, store B is forecast 6 and sells 8.\nEach store misses by 2. Added up, the forecast is 12 and sales are 12, so the item misses by 0.",
        transform=ax.transAxes, va="center", fontsize=11, color="#555555", linespacing=1.5)
ax.set_yticks([0, 1], names, fontsize=12.5)
ax.invert_yaxis()
ax.set_xlim(0, max(vals) * 1.2)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest, 650 items with every store that sells them. Volume weighted.")
viz.save(fig, "p3_06_planning_level")

# %% [markdown]
# ## 8. What each method costs
#
# Accuracy is one half of the choice. The other is the cost of running and explaining it.
# Times are for one computer core, per 1,000 series, for one forecast.

# %%
heavy = np.load(config.PROCESSED / "backtest" / "heavy.npz", allow_pickle=True)
cost = pd.Series(heavy["seconds_per_1000_series"], index=heavy["names"])
print("methods that failed:", list(heavy["failed"]))
cost.round(2)

# %%
ml_file = np.load(config.PROCESSED / "backtest" / "ml.npz", allow_pickle=True)
ml_seconds = pd.Series(ml_file["seconds"], index=ml_file["names"]) / len(res.sample["origin_idx"])
n_per_origin = res.sample["eligible"].sum(axis=0).mean()
ml_cost = ml_seconds["lgbm_promotion"] / n_per_origin * 1000
print(f"Machine learning: {ml_seconds['lgbm_promotion']:.0f}s to train and forecast {n_per_origin:,.0f} series, "
      f"{ml_cost:.1f}s per 1,000 series")

# %%
shown = pd.Series({"13 week average": 0.01, "Croston": cost["croston"], "Exponential smoothing (ETS)": cost["ets"],
                   "Theta": cost["theta"], "Machine learning": ml_cost, "Seasonal Holt Winters": cost["holt_winters"],
                   "ARIMA": cost["arima"]}).sort_values()
fig = viz.new_fig(9.5, 5.0)
ratio = cost["arima"] / cost["ets"]
top = viz.title_block(
    fig,
    f"ARIMA takes {ratio:.0f} times longer than exponential smoothing, and only matches a plain average",
    "Computer time to produce one forecast for 1,000 store and item series, on one core.",
)
ax = fig.add_axes([0.28, 0.08, 0.66, top - 0.08])
ax.barh(range(len(shown)), shown.values, height=0.5, color=[viz.BLUE if n == "ARIMA" else viz.CONTEXT for n in shown.index])
for i, (n, v) in enumerate(shown.items()):
    label = f"{v:.0f} seconds" if v >= 1 else "under 1 second"
    ax.text(v + shown.max() * 0.015, i, label, va="center", fontsize=11.5, fontweight="bold" if n == "ARIMA" else "normal")
ax.set_yticks(range(len(shown)), list(shown.index), fontsize=12)
ax.invert_yaxis()
ax.set_xlim(0, shown.max() * 1.25)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: timed on 300 series, one core. Machine learning time includes training. Holt Winters failed on short histories.")
viz.save(fig, "p3_07_cost_of_methods")

# %%
# ARIMA and seasonal Holt Winters against ETS, on the same small slice (the last two forecast dates).
pick, ks = heavy["pick"], heavy["ks"]
sl_act = res.actual[pick][:, ks, :]
sl_ok = res.scored[pick][:, ks, :]
sl_w = np.broadcast_to(res.sample["weights"][pick][:, None, None], sl_act.shape)
rows = []
for name in ["ets", "arima", "holt_winters"]:
    f = heavy[name]
    ok = sl_ok & np.isfinite(f)
    rows.append((name, int(ok.sum()), metrics.wape(sl_act[ok], f[ok], sl_w[ok]), metrics.bias(sl_act[ok], f[ok], sl_w[ok])))
ma = res.forecasts["ma13_calendar"][pick][:, ks, :]
ok = sl_ok & np.isfinite(ma)
rows.append(("ma13_calendar", int(ok.sum()), metrics.wape(sl_act[ok], ma[ok], sl_w[ok]), metrics.bias(sl_act[ok], ma[ok], sl_w[ok])))
pd.DataFrame(rows, columns=["method", "weeks scored", "wape", "bias"]).round(3)

# %% [markdown]
# ## 9. Which method for which kind of demand, and how wrong could we be?
#
# The rule for the champion. For each kind of demand, take the simplest method that is
# within one point of the most accurate, and drop any method that leans 5% or more in
# one direction. The choice is made by `src/champions.py`.
#
# A single number invites false confidence, so each forecast also gets a planning range
# built from how far the same kind of forecast missed before, by kind of demand and by
# how far ahead. The test of a range is simple: do about 8 in 10 outcomes land inside it?
# The range is set on the first five forecast dates and judged on the last three, which
# it has never seen.

# %%
from src import champions

out = champions.build(res)
mapping, coverage, item_table = out["mapping"], out["coverage"], out["item_range"]
mapping

# %%
# What each candidate does for each kind of demand, which is what the rule looks at.
cand = champions.CANDIDATES
by_kind = res.by_pattern(cand)
pd.concat([by_kind.pivot(index="pattern", columns="method", values="wape").add_suffix(" wape"),
           by_kind.pivot(index="pattern", columns="method", values="bias").add_suffix(" bias")], axis=1).loc[
    ["steady", "variable", "occasional", "lumpy"]].round(3)

# %%
coverage.round(3)

# %%
cov = coverage[coverage.kind_of_demand.isin(["steady", "variable", "occasional", "lumpy"])]
overall = float(coverage[coverage.kind_of_demand == "all"].share_inside_range.iloc[0])
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"The planning range held {overall:.0%} of outcomes, against a target of 80%",
    "Share of weekly outcomes between the low and high end of the range, on forecast dates the range had not seen.",
)
ax = fig.add_axes([0.20, 0.10, 0.74, top - 0.10])
ax.barh(range(len(cov)), cov.share_inside_range * 100, height=0.5, color=viz.BLUE)
ax.axvline(80, color=viz.INK_SOFT, lw=1.5)
ax.text(80.8, len(cov) - 0.45, "Target 80%", fontsize=11, color=viz.INK_SOFT, va="center")
for i, v in enumerate(cov.share_inside_range):
    ax.text(v * 100 - 1.5, i, f"{v:.0%}", va="center", ha="right", fontsize=13, fontweight="bold", color="white")
ax.set_yticks(range(len(cov)), [k.capitalize() for k in cov.kind_of_demand], fontsize=12.5)
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest. Range set on the first 5 forecast dates, judged on the last 3.")
viz.save(fig, "p3_08_range_coverage")


# %% [markdown]
# ## 11. One forecast in practice
#
# A typical A item, picked as the middle one by volume so the example is not a favourite.
# The forecast is shown as it stood on the last forecast date, with the planning range, and
# then what actually happened over the following 12 weeks.

# %%
import duckdb

panel = fd.load_panel(duckdb.connect())
k = len(s["origin_idx"]) - 1
o = int(s["origin_idx"][k])
rows_k = np.flatnonzero(s["eligible"][:, k])
by_item = pd.DataFrame({"item": s["item_nbr"][rows_k], "abc": s["item_abc"][rows_k],
                        "units": np.nansum(res.actual[rows_k, k, :], axis=1)}).groupby("item").agg(units=("units", "sum"), abc=("abc", "first"))
a_items = by_item[by_item.abc == "A"].sort_values("units")
item_pick = int(a_items.index[len(a_items) // 2])
members = rows_k[s["item_nbr"][rows_k] == item_pick]
family = panel.series.family.iloc[s["rows"][members[0]]].title()
history = np.nansum(panel.y[s["rows"][members]][:, o - 25: o + 1], axis=0)
fc_item = np.nansum(res.forecasts["champion"][members, k, :], axis=0)
actual_item = np.nansum(res.actual[members, k, :], axis=0)
bands = np.digitize(np.arange(1, 13), [5, 9])
lo_item = fc_item * (1 + item_table.low.to_numpy()[bands])
hi_item = fc_item * (1 + item_table.high.to_numpy()[bands])
inside = int(((actual_item >= lo_item) & (actual_item <= hi_item)).sum())
item_lean = (fc_item.sum() - actual_item.sum()) / actual_item.sum()
print(f"item {item_pick} ({family}), {len(members)} stores, range held {inside} of 12 weeks")

# %%
past_weeks = panel.weeks[o - 25: o + 1]
future_weeks = panel.weeks[o + 1: o + 13]
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"A typical A item: the actual weeks landed inside the range {inside} times out of 12",
    f"{family}, all {len(members)} stores added up, forecast made on {panel.weeks[o]:%d %B %Y}. Dots are actual sales. "
    f"Over the 12 weeks the forecast ran {abs(item_lean):.0%} {'above' if item_lean > 0 else 'below'} actual sales.",
)
ax = fig.add_axes([0.08, 0.12, 0.88, top - 0.12])
ax.plot(past_weeks, history, color=viz.CONTEXT, lw=2.4)
ax.fill_between(future_weeks, lo_item, hi_item, color=viz.BLUE, alpha=0.16, lw=0)
ax.plot(future_weeks, fc_item, color=viz.BLUE, lw=3)
ax.scatter(future_weeks, actual_item, color=viz.INK, s=38, zorder=4, edgecolor=viz.SURFACE, linewidth=1.5)
ax.axvline(panel.weeks[o] + pd.Timedelta(days=3), color=viz.AXIS, lw=1)
y_top = max(history.max(), hi_item.max()) * 1.18
ax.set_ylim(0, y_top)
ax.text(panel.weeks[o - 25], y_top * 0.96, "History", ha="left", fontsize=11.5, color=viz.INK_SOFT)
ax.text(panel.weeks[o] + pd.Timedelta(days=12), y_top * 0.96, "Forecast, with the planning range", fontsize=11.5, color=viz.INK_SOFT)
ax.yaxis.set_major_formatter(lambda v, _: f"{int(v):,}")
ax.set_xticks([panel.weeks[o - 25], panel.weeks[o - 12], panel.weeks[o], panel.weeks[o + 12]],
              [f"{d:%b %Y}" for d in (panel.weeks[o - 25], panel.weeks[o - 12], panel.weeks[o], panel.weeks[o + 12])])
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
ax.legend(handles=[Line2D([], [], color=viz.CONTEXT, lw=2.4, label="Past sales (history)"),
                   Line2D([], [], color=viz.BLUE, lw=3, label="Forecast"),
                   Patch(facecolor=viz.BLUE, alpha=0.16, label="Planning range"),
                   Line2D([], [], color=viz.INK, marker="o", ls="", markersize=6, label="Actual sales in the 12 weeks")],
          loc="lower left", frameon=False, fontsize=11)
viz.light_grid(ax)
viz.source(fig, "Source: rolling backtest. Units per week. The range is the 10th to 90th percentile of past misses at item level.")
viz.save(fig, "p3_09_one_forecast")

# %% [markdown]
# ## 12. Which items lean one way?
#
# A forecast that is wrong in both directions averages out. One that is low week after week
# builds stockouts, and one that is high builds stock. This backtests the champion on every
# item, not just the 650 in the sample, and flags an item when it missed in the same direction
# by more than 10% on at least six of the eight forecast dates.

# %%
acc = pd.read_csv(config.OUTPUTS / "item_forecast_accuracy.csv")
lean = (acc.groupby("lean").agg(items=("item_nbr", "size"), units=("units_scored", "sum")))
lean["pct_items"] = 100 * lean["items"] / lean["items"].sum()
lean["pct_units"] = 100 * lean.units / lean.units.sum()
lean.round(1)

# %%
order_lean = ["consistently low", "balanced", "consistently high"]
lean = lean.reindex(order_lean).fillna(0)
fig = viz.new_fig(9.5, 4.8)
top = viz.title_block(
    fig,
    f"{lean.loc['consistently low', 'pct_items']:.0f}% of items, {lean.loc['consistently low', 'pct_units']:.0f}% of volume, are forecast too low week after week",
    "Share of items and share of volume, by the direction the forecast missed on at least six of eight forecast dates.",
)
ax = fig.add_axes([0.26, 0.07, 0.70, top - 0.07])
y = np.arange(3)
ax.barh(y - 0.19, lean.pct_items, height=0.32, color=viz.CONTEXT, label="Share of items")
ax.barh(y + 0.19, lean.pct_units, height=0.32, color=viz.BLUE, label="Share of volume")
for yi, a_, b_ in zip(y, lean.pct_items, lean.pct_units):
    ax.text(a_ + 1.2, yi - 0.19, f"{a_:.0f}%", va="center", fontsize=11.5, color=viz.INK_SOFT)
    ax.text(b_ + 1.2, yi + 0.19, f"{b_:.0f}%", va="center", fontsize=11.5, fontweight="bold")
ax.set_yticks(y, [n.capitalize() for n in order_lean], fontsize=12.5)
ax.invert_yaxis()
ax.set_xlim(0, max(lean.pct_items.max(), lean.pct_units.max()) * 1.15)
ax.get_xaxis().set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
ax.legend(loc="lower right", frameon=False, fontsize=11, handlelength=1.2)
viz.source(fig, "Source: backtest of the champion method on every item, 8 forecast dates, stores added up.")
viz.save(fig, "p3_10_items_that_lean")

# %%
# The list a planner would work from: biggest items that lean low.
acc[acc.lean == "consistently low"].sort_values("units_scored", ascending=False)[
    ["item_nbr", "family", "abc", "units_scored", "bias", "dates_under_forecast"]].head(10).round(2)

# %% [markdown]
# ## 13. The forecast for the next 12 weeks
#
# From the last complete week, 7 August 2017. Every active series has a forecast and a
# planning range. The chain total is shown here with an indicative range taken from how
# far chain level forecasts missed on the eight backtest dates.

# %%
fc = pd.read_parquet(config.PROCESSED / "forecast_next12.parquet")
chain_fc = fc.groupby("week_start").forecast.sum()
full = np.load(config.PROCESSED / "backtest" / "full_item_level.npz", allow_pickle=True)
A_chain, F_chain = full["actual"].sum(axis=0), full["forecast"].sum(axis=0)
rel_chain = (A_chain - F_chain) / F_chain
bands = np.digitize(np.arange(1, 13), [5, 9])
q_low = np.array([np.quantile(rel_chain[:, bands == b], 0.10) for b in range(3)])
q_high = np.array([np.quantile(rel_chain[:, bands == b], 0.90) for b in range(3)])
chain_low = chain_fc.to_numpy() * (1 + q_low[bands])
chain_high = chain_fc.to_numpy() * (1 + q_high[bands])

con = duckdb.connect()
weekly_path = (config.PROCESSED / "weekly_demand.parquet").as_posix()
hist = con.execute(f"""
    SELECT week_start, SUM(units) AS units FROM read_parquet('{weekly_path}')
    WHERE week_start >= DATE '2016-08-15' GROUP BY 1 ORDER BY 1""").df().set_index("week_start").units
hist.index = pd.to_datetime(hist.index)
# The forecast covers 98% of recent volume. For the comparison with recent weeks, use the same series on both sides.
series_in_forecast = fc[["store_nbr", "item_nbr"]].drop_duplicates()
con.register("series_in_forecast", series_in_forecast)
hist_like = con.execute(f"""
    SELECT w.week_start, SUM(w.units) AS units FROM read_parquet('{weekly_path}') w
    JOIN series_in_forecast f USING (store_nbr, item_nbr)
    WHERE w.week_start >= DATE '2017-02-06' GROUP BY 1 ORDER BY 1""").df().set_index("week_start").units
hist_like.index = pd.to_datetime(hist_like.index)
last_year = hist.loc["2016-08-15":"2016-10-31"]          # the same 12 weeks, 52 weeks earlier, whole range
recent = hist_like.tail(26)
growth = chain_fc.sum() / last_year.sum() - 1
vs_recent = chain_fc.sum() / recent.tail(12).sum() - 1
print(f"next 12 weeks: {chain_fc.sum() / 1e6:.1f} million units, {growth:+.0%} on the same weeks last year ({last_year.sum() / 1e6:.1f} million, whole range), "
      f"{vs_recent:+.0%} on the last 12 weeks for the same series ({recent.tail(12).sum() / 1e6:.1f} million)")
print("The forecast sits below the last 12 weeks because it follows the recent weeks that did not hold the 1st of a month.")

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"The next 12 weeks: {chain_fc.sum() / 1e6:.0f} million units, {abs(growth):.0%} {'above' if growth >= 0 else 'below'} the same weeks last year",
    f"Weekly units, whole range. The blue line sits above the pale line (last year), hence the {abs(growth):.0%}. "
    f"Against the last 12 weeks of actual sales (dark grey) it is {abs(vs_recent):.0%} {'higher' if vs_recent >= 0 else 'lower'}.",
)
ax = fig.add_axes([0.08, 0.12, 0.88, top - 0.12])
ly_x = last_year.index + pd.Timedelta(weeks=52)
ax.plot(recent.index, recent.values / 1e6, color=viz.CONTEXT, lw=2.4, label="Actual, last 26 weeks")
ax.plot(ly_x, last_year.values / 1e6, color="#d9d8d1", lw=2.2, label="Same weeks last year")
ax.fill_between(chain_fc.index, chain_low / 1e6, chain_high / 1e6, color=viz.BLUE, alpha=0.16, lw=0)
ax.plot(chain_fc.index, chain_fc.values / 1e6, color=viz.BLUE, lw=3, label="Forecast, with planning range")
ax.set_ylim(4, 8.3)
ax.set_yticks([4, 5, 6, 7], ["4M", "5M", "6M", "7M"])
tick_weeks = [recent.index[0], recent.index[9], recent.index[18], chain_fc.index[2], chain_fc.index[11]]
ax.set_xticks(tick_weeks, [f"{d:%b %Y}" for d in tick_weeks])
ax.legend(loc="upper left", frameon=False, fontsize=11.5, ncol=1)
viz.light_grid(ax)
viz.source(fig, "Source: forecast from 7 August 2017. Range from chain level misses on 8 backtest dates, so indicative. Axis starts at 4 million.")
viz.save(fig, "p3_11_next_12_weeks")
