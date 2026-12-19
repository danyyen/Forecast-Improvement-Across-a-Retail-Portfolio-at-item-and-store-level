# %% [markdown]
# # Phase 4, step 2: how much extra demand does a promotion create?
#
# A promoted week is light (1 to 3 days on promotion) or heavy (4 to 7 days). The baseline
# for a shelf is its own normal level, and the uplift is how far promoted weeks sit above it.
#
# Two methods sit side by side. A shelf level regression compares each promoted week with the
# shelf's own normal level, after removing what every shelf did that week. A before and after
# check compares each heavy promotion with the 4 normal weeks before it.
#
# One result shapes everything below. The lift depends on how often a shelf sells. A shelf that
# sells on 6 or 7 days of the week shows demand directly. A shelf that sells on a few days is also
# moved by whether it was stocked, so its lift includes availability. The headline is read on
# daily sellers, who hold about 64% of the units, and the slower bands sit beside it.
#
# Run `python -m src.promo_uplift` first if `outputs/promo` is empty.

# %%
import numpy as np
import pandas as pd

from src import config, promo_uplift, viz

OUT = config.OUTPUTS / "promo"
if not (OUT / "uplift_selling_bands.csv").exists():
    promo_uplift.run()
effects = pd.read_csv(OUT / "uplift_by_group.csv")
check = pd.read_csv(OUT / "uplift_before_after_check.csv")
position = pd.read_csv(OUT / "uplift_by_run_position.csv").set_index("effect")
bands = pd.read_csv(OUT / "uplift_selling_bands.csv").set_index("band")
coverage = pd.read_csv(OUT / "uplift_category_coverage.csv")

CLEAN = promo_uplift.CLEAN_BAND
SHORT = {promo_uplift.BANDS[3]: "Daily sellers", promo_uplift.BANDS[2]: "Most days",
         promo_uplift.BANDS[1]: "Some days", promo_uplift.BANDS[0]: "Few days"}
ORDER = [promo_uplift.BANDS[3], promo_uplift.BANDS[2], promo_uplift.BANDS[1], promo_uplift.BANDS[0]]


def pct(x: float) -> str:
    return f"{x:+.0f}%".replace("+", "Up ").replace("-", "Down ")


# %% [markdown]
# ## 1. The size of the lift depends on how often the shelf sells

# %%
by_band = effects[effects.kind_of_group == "selling frequency"].pivot(index="group", columns="effect", values="uplift_pct").loc[ORDER]
by_band.join(bands[["shelves", "share_of_units_pct"]]).round(1)

# %%
heavy = effects[(effects.kind_of_group == "selling frequency") & (effects.effect == "heavy")].set_index("group").loc[ORDER]
headline = heavy.loc[CLEAN, "uplift_pct"]
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Heavy promotions lift daily sellers by about {headline:.0f}%",
    "A heavy promoted week (4 to 7 days) against the shelf's normal level. Slower shelves show more "
    "because being stocked also moves their sales.",
)
ax = fig.add_axes([0.25, 0.14, 0.66, top - 0.14])
for i, band in enumerate(ORDER):
    r = heavy.loc[band]
    colour = viz.BLUE if band == CLEAN else viz.CONTEXT
    ax.hlines(i, 0, r.uplift_pct, color=colour, lw=2, alpha=0.55)
    ax.scatter([r.uplift_pct], [i], s=170, color=colour, zorder=3, edgecolor=viz.SURFACE, linewidth=2)
    ax.text(r.uplift_pct + 8, i, f"{r.uplift_pct:.0f}%", va="center", fontsize=14, fontweight="bold" if band == CLEAN else "normal")
labels = [f"{SHORT[b]}\n{bands.loc[b, 'share_of_units_pct']:.0f}% of units" for b in ORDER]
ax.set_yticks(range(len(ORDER)), labels, fontsize=12)
ax.set_ylim(len(ORDER) - 0.5, -0.5)
ax.set_xlim(0, 250)
ax.set_xticks([0, 100, 200], ["Normal week", "Double", "Triple"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, f"Source: weekly sales, June 2015 to August 2017, {int(heavy.shelves.sum()):,} shelves. Every value has a 95% range within 4 points.")
viz.save(fig, "p4_01_uplift_by_selling_frequency")

# %% [markdown]
# ## 2. Which categories respond most (daily sellers)
#
# Produce, deli and several small categories have almost no daily sellers, so they have no clean
# read here. They are listed in `uplift_category_coverage.csv` and stay a stated limit.

# %%
cats = effects[(effects.kind_of_group == "category") & (effects.effect == "heavy")].sort_values("uplift_pct", ascending=False).reset_index(drop=True)
cats[["group", "uplift_pct", "low_pct", "high_pct", "weeks_with_effect", "shelves"]].round(1)

# %%
no_read = coverage[~coverage.category.isin(cats.group) & (coverage.selected_shelves >= 300)]
no_read[["category", "selected_shelves", "daily_sellers", "heavy_weeks_on_daily_sellers"]]

# %%
hi, lo = cats.iloc[0], cats.iloc[-1]
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"{hi.group} lifts most, {lo.group.lower()} least",
    "A heavy promoted week against normal, on daily sellers. Produce, deli and other categories "
    "sell too few days a week for a clean read.",
)
ax = fig.add_axes([0.24, 0.12, 0.62, top - 0.12])
for i, r in cats.iterrows():
    colour = viz.BLUE if i in (0, len(cats) - 1) else viz.CONTEXT
    ax.hlines(i, r.low_pct, r.high_pct, color=colour, lw=2.4)
    ax.scatter([r.uplift_pct], [i], s=100, color=colour, zorder=3, edgecolor=viz.SURFACE, linewidth=1.6)
    ax.text(1.02, i, f"{r.uplift_pct:.0f}%", transform=ax.get_yaxis_transform(), va="center", fontsize=12,
            fontweight="bold" if i in (0, len(cats) - 1) else "normal")
ax.set_yticks(range(len(cats)), cats.group, fontsize=12)
ax.set_ylim(len(cats) - 0.5, -0.5)
ax.set_xlim(0, 90)
ax.set_xticks([0, 25, 50, 75], ["Normal week", "25% up", "50% up", "75% up"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, "Source: weekly sales, June 2015 to August 2017. Dots are the lift, lines the 95% range.")
viz.save(fig, "p4_02_uplift_by_category")

# %% [markdown]
# ## 3. The week after a promotion

# %%
post = effects[(effects.kind_of_group == "selling frequency") & (effects.effect == "post")].set_index("group").loc[ORDER]
pre = effects[(effects.kind_of_group == "selling frequency") & (effects.effect == "pre")].set_index("group").loc[ORDER]
pd.DataFrame({"week before": pre.uplift_pct, "week after": post.uplift_pct}).round(1)

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "Slower shelves sell less the week after a promotion",
    "Change in sales the week after a heavy promotion ends, against a normal week. Daily sellers show no dip, "
    "which fits shelves that stay stocked.",
)
ax = fig.add_axes([0.04, 0.17, 0.92, top - 0.17])
values = [post.loc[b, "uplift_pct"] for b in ORDER]
ax.bar(range(len(ORDER)), values, width=0.5, color=[viz.CONTEXT if b == CLEAN else viz.BLUE for b in ORDER])
for i, v in enumerate(values):
    ax.text(i, v + (1.2 if v > 0 else -1.2), pct(v), ha="center", va="bottom" if v > 0 else "top", fontsize=14, fontweight="bold")
ax.axhline(0, color=viz.AXIS, lw=1)
ax.set_xticks(range(len(ORDER)), [f"{SHORT[b]}" for b in ORDER], fontsize=12.5)
ax.set_ylim(min(values) * 1.45, abs(min(values)) * 0.55)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
viz.source(fig, "Source: weekly sales, June 2015 to August 2017. The data holds no stock levels, so stock running down stays an untested explanation.")
viz.save(fig, "p4_03_week_after_a_promotion")

# %% [markdown]
# ## 4. The two methods agree on daily sellers

# %%
start = position.loc["heavy_start"]
ba = check[(check.kind_of_group == "selling frequency") & (check.group == CLEAN)].iloc[0]
pd.DataFrame({"regression, first heavy week": [start.uplift_pct, start.low_pct, start.high_pct],
              "before and after, average": [ba.average_uplift_pct, np.nan, np.nan],
              "before and after, median": [ba.median_uplift_pct, np.nan, np.nan]}, index=["uplift_pct", "low", "high"]).round(1)

# %%
fig = viz.new_fig(9.5, 4.6)
top = viz.title_block(
    fig,
    "Two methods land within 5 points of each other",
    f"First week of a heavy promotion on daily sellers. The check compares {int(ba.promotion_starts):,} promotions with the 4 normal weeks before each.",
)
viz.stat_tiles(fig, [("Lift in the first heavy promoted week", [
    (f"+{start.uplift_pct:.0f}%", "Shelf level regression, which allows for busy weeks"),
    (f"+{ba.average_uplift_pct:.0f}%", "Before and after check, the average promotion"),
    (f"+{ba.median_uplift_pct:.0f}%", "Before and after check, the typical single promotion"),
    (f"{ba.share_with_no_lift_pct:.0f}%", "of promotions show no lift at all"),
])], top=top, bottom=0.10)
viz.source(fig, "Source: weekly sales, June 2015 to August 2017.")
viz.save(fig, "p4_04_two_methods_agree")

# %% [markdown]
# ## 5. Later weeks of a promotion run lift more than the first
#
# On daily sellers the first heavy week lifts about 48% and the weeks that follow about 61%.
# A promotion that starts part way through a week has fewer promoted days in that first week.

# %%
position[["uplift_pct", "low_pct", "high_pct", "weeks_with_effect"]].round(1)

# %% [markdown]
# ## 6. The two methods side by side, by category (daily sellers)

# %%
both = (cats[["group", "uplift_pct"]].rename(columns={"uplift_pct": "regression_heavy_pct"})
        .merge(check[check.kind_of_group == "category"][["group", "promotion_starts", "average_uplift_pct", "median_uplift_pct", "share_with_no_lift_pct"]], on="group"))
both.round(1)
