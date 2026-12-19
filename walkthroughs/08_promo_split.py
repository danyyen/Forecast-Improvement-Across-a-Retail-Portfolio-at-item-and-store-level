# %% [markdown]
# # Phase 4, step 3: how much of next week's forecast is promotion?
#
# The production forecast knows the promotions agreed with the account for the next two weeks.
# The champion model is run twice for those weeks with everything else the same. Once with the
# plan, which reproduces the production forecast. Once with the plan removed, which is the baseline.
# The difference is the promotion effect, and baseline plus promotion effect adds up to the forecast.
#
# Weeks 3 to 12 have no known promotion, so they are not split. A planner reads them as one number
# for promotions not yet known.
#
# Run `python -m src.promo_split` first if `outputs/promo/forecast_split_weekly.csv` is missing.

# %%
import numpy as np
import pandas as pd

from src import config, promo_split, promo_uplift, viz

OUT = config.OUTPUTS / "promo"
if not (OUT / "forecast_split_check_by_status.csv").exists():
    promo_split.run()
weekly = pd.read_csv(OUT / "forecast_split_weekly.csv")
items = pd.read_csv(OUT / "forecast_promotion_split_item.csv")
check = pd.read_csv(OUT / "forecast_split_check.csv")
status = pd.read_csv(OUT / "forecast_split_check_by_status.csv")
listing = pd.read_csv(OUT / "forecast_promotion_check_list.csv")
reconciliation = pd.read_csv(OUT / "forecast_split_reconciliation.csv").iloc[0]

BANDS = promo_uplift.BANDS
SHORT = {BANDS[3]: "Daily sellers", BANDS[2]: "Most days", BANDS[1]: "Some days", BANDS[0]: "Few days"}
ORDER = [BANDS[3], BANDS[2], BANDS[1], BANDS[0]]


def thousands(x: float) -> str:
    return f"{x / 1000:,.0f}k"


# %% [markdown]
# ## 1. The split adds up
#
# The run with the plan is compared with the stored production forecast for every series and week.

# %%
reconciliation

# %%
weekly[["week_start", "series_split", "series_light", "series_heavy", "forecast", "baseline", "promotion_effect",
        "promotion_share_of_forecast_pct", "split_share_of_forecast_pct"]].round(1)

# %% [markdown]
# ## 2. Where the promotion volume sits

# %%
by_cat = items.groupby("family").agg(forecast=("forecast", "sum"), promotion_effect=("promotion_effect", "sum")).reset_index()
by_cat["share_of_category_pct"] = 100 * by_cat.promotion_effect / by_cat.forecast
total_effect = by_cat.promotion_effect.sum()
total_forecast = by_cat.forecast.sum()
show = by_cat.sort_values("promotion_effect", ascending=False).head(8).reset_index(drop=True)
show.round(1)

# %%
top_two = show.promotion_effect.iloc[:2].sum() / total_effect * 100
fig = viz.new_fig(9.5, 5.6)
top = viz.title_block(
    fig,
    f"{show.family.iloc[0]} and {show.family.iloc[1].lower()} hold {top_two:.0f}% of the promotion volume",
    f"Units added by promotions already agreed for the next two weeks. In total {thousands(total_effect)} units, "
    f"{100 * total_effect / total_forecast:.1f}% of the two week forecast.",
)
ax = fig.add_axes([0.20, 0.08, 0.62, top - 0.08])
for i, r in show.iterrows():
    colour = viz.BLUE if i < 2 else viz.CONTEXT
    ax.barh(i, r.promotion_effect, color=colour, height=0.62)
    ax.text(r.promotion_effect + show.promotion_effect.max() * 0.02, i, f"{thousands(r.promotion_effect)}  ({r.share_of_category_pct:.0f}% of its forecast)",
            va="center", fontsize=11.5, fontweight="bold" if i < 2 else "normal")
ax.set_yticks(range(len(show)), show.family, fontsize=12)
ax.set_ylim(len(show) - 0.5, -0.5)
ax.set_xlim(0, show.promotion_effect.max() * 1.9)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: champion forecast for 14 and 21 August 2017 run with and without the agreed promotion plan.")
viz.save(fig, "p4_05_promotion_volume_by_category")

# %% [markdown]
# ## 3. Is the promotion effect believable?
#
# Three measures sit side by side for a heavy promoted week. The shelf regression of step 2. The lift the
# model implies (forecast against its own no promotion baseline). And the lift against each series' own
# normal level, the average of its last 26 weeks without a promoted day.

# %%
heavy = check[check.promotion == "heavy"].set_index("band").loc[ORDER]
heavy[["series_weeks", "model_median_lift_pct", "normal_level_median_lift_pct", "regression_lift_pct", "share_inside_pct"]].round(1)

# %%
status[(status.promotion == "heavy")].round(1)

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    "Three ways to measure the lift agree on daily sellers",
    "A heavy promoted week against normal. On slower shelves the measures spread apart, and the forecast carries the lowest of them.",
)
ax = fig.add_axes([0.25, 0.20, 0.68, top - 0.20])
series = [("regression_lift_pct", "Shelf regression", viz.BLUE, "o", 260, 3),
          ("normal_level_median_lift_pct", "Own normal level", viz.CONTEXT, "s", 150, 4),
          ("model_median_lift_pct", "Forecast model", viz.INK, "D", 60, 5)]
for i, band in enumerate(ORDER):
    r = heavy.loc[band]
    vals = [r[c] for c, *_ in series]
    ax.hlines(i, min(vals), max(vals), color=viz.AXIS, lw=3, zorder=1)
    for (col, label, colour, marker, size, z) in series:
        ax.scatter([r[col]], [i], s=size, color=colour, marker=marker, zorder=z, edgecolor=viz.SURFACE, linewidth=1.2,
                   label=label if i == 0 else None)
    ax.text(max(vals) + 9, i, f"{min(vals):.0f}% to {max(vals):.0f}%", va="center", fontsize=12.5,
            fontweight="bold" if band == BANDS[3] else "normal")
ax.set_yticks(range(len(ORDER)), [SHORT[b] for b in ORDER], fontsize=12.5)
ax.set_ylim(len(ORDER) - 0.5, -0.5)
ax.set_xlim(0, 250)
ax.set_xticks([0, 50, 100, 150, 200], ["Normal week", "50% up", "Double", "150% up", "Triple"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.10), ncol=3, frameon=False, fontsize=11.5, handletextpad=0.3, columnspacing=1.6)
viz.source(fig, "Source: weekly sales to August 2017 and the forecast for 14 and 21 August 2017. Dots show the typical lift in each measure.")
viz.save(fig, "p4_06_three_measures_of_lift")

# %% [markdown]
# ## 4. The short list for a planner
#
# Daily seller series weeks where the model's lift is outside half to double the regression lift, with the
# largest unit gaps first. Most of the list is light promotions, where a small typical lift makes the range narrow.

# %%
listing.groupby(["promo_class", "lift_check"]).size().rename("series_weeks").reset_index()

# %%
listing[listing.promo_class == "heavy"].head(15)
