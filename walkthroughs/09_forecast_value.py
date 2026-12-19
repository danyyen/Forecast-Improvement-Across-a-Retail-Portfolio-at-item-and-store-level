# %% [markdown]
# # Phase 4, step 4: what does each layer of the forecast add?
#
# Forecast value added is the accuracy a layer gains over the one before it. The five layers are repeat
# last week, the 13 week average with a calendar adjustment (the benchmark), then machine learning on
# history, with the calendar, and with the promotion plan. Every number comes from the Phase 3
# backtest: 8 forecast dates, 25,426 store and item series, weeks 1 to 12 ahead.
#
# The promotion plan is known two weeks ahead, so the last layer can only change weeks 1 and 2. The ladder
# is read for promoted and normal weeks apart.
#
# Run `python -m src.forecast_value` first if `outputs/promo/forecast_value_added.csv` is missing.

# %%
import numpy as np
import pandas as pd

from src import config, forecast_value, promo_uplift, viz

OUT = config.OUTPUTS / "promo"
if not (OUT / "forecast_value_added.csv").exists():
    forecast_value.run()
fva = pd.read_csv(OUT / "forecast_value_added.csv")
KEYS = forecast_value.KEYS
SHORT = {"naive": "Repeat last week", "ma13_calendar": "13 week average, calendar adjusted", "lgbm_history": "Machine learning on history",
         "lgbm_calendar": "Plus the calendar", "lgbm_promotion": "Plus the promotion plan"}


def reading(name: str) -> pd.DataFrame:
    return fva[fva.reading == name].set_index("layer").loc[KEYS]


# %% [markdown]
# ## 1. The ladder over all weeks

# %%
allw = reading("All weeks")
allw[["accuracy_pct", "gain_points", "bias_pct"]].round(1)

# %%
ml_gain = allw.accuracy_pct["lgbm_promotion"] - allw.accuracy_pct["ma13_calendar"]
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"Machine learning adds {ml_gain:.1f} points to a simple average",
    "Forecast accuracy for one item in one store, weeks 1 to 12 ahead. The points added by each layer are on the right.",
)
ax = fig.add_axes([0.31, 0.12, 0.50, top - 0.12])
for i, key in enumerate(KEYS):
    r = allw.loc[key]
    colour = viz.BLUE if key.startswith("lgbm") else viz.CONTEXT
    ax.hlines(i, 50, r.accuracy_pct, color=colour, lw=2, alpha=0.55)
    ax.scatter([r.accuracy_pct], [i], s=170, color=colour, zorder=3, edgecolor=viz.SURFACE, linewidth=2)
    ax.text(r.accuracy_pct - 0.9, i - 0.30, f"{r.accuracy_pct:.1f}%", ha="right", va="center", fontsize=13, fontweight="bold")
    if i:
        ax.text(1.02, i, f"+{r.gain_points:.1f} points", transform=ax.get_yaxis_transform(), va="center", fontsize=12.5,
                color=viz.BLUE if key.startswith("lgbm") else viz.INK_SOFT, fontweight="bold" if key.startswith("lgbm") else "normal")
ax.set_yticks(range(len(KEYS)), [SHORT[k] for k in KEYS], fontsize=12)
ax.set_ylim(len(KEYS) - 0.4, -0.7)
ax.set_xlim(50, 70)
ax.set_xticks([50, 55, 60, 65, 70], ["50%", "55%", "60%", "65%", "70%"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest, 8 forecast dates from October 2016 to May 2017, 2.3 million scored weeks. Accuracy is 100% minus WAPE.")
viz.save(fig, "p4_07_forecast_value_added")

# %% [markdown]
# ## 2. Where the promotion plan helps
#
# Weeks 1 and 2 only, because the plan is known for those weeks. The "without" dot is the same model
# with the calendar and no promotion plan.

# %%
rows = {"Heavy promoted weeks": "Weeks 1 and 2, heavy promoted", "Light promoted weeks": "Weeks 1 and 2, light promoted",
        "Normal weeks": "Weeks 1 and 2, normal"}
plan = pd.DataFrame({label: {"without": reading(name).accuracy_pct["lgbm_calendar"], "with": reading(name).accuracy_pct["lgbm_promotion"],
                             "share_of_units_pct": fva[fva.reading == name].share_of_units_pct.iloc[0]}
                     for label, name in rows.items()}).T
plan["gain"] = plan["with"] - plan["without"]
plan.round(1)

# %%
fig = viz.new_fig(9.5, 4.8)
top = viz.title_block(
    fig,
    f"The promotion plan adds {plan.loc['Heavy promoted weeks', 'gain']:.0f} points in heavy promoted weeks",
    "Forecast accuracy in weeks 1 and 2, where the agreed promotions are known, with and without the plan.",
)
ax = fig.add_axes([0.27, 0.19, 0.66, top - 0.19])
for i, (label, r) in enumerate(plan.iterrows()):
    ax.hlines(i, r["without"], r["with"], color=viz.AXIS, lw=3, zorder=1)
    ax.scatter([r["without"]], [i], s=330, color=viz.CONTEXT, zorder=3, edgecolor=viz.SURFACE, linewidth=1.5,
               label="Without the plan" if i == 0 else None)
    ax.scatter([r["with"]], [i], s=130, color=viz.BLUE, zorder=4, edgecolor=viz.SURFACE, linewidth=1.5,
               label="With the plan" if i == 0 else None)
    ax.text(max(r["with"], r["without"]) + 1.0, i, f"{r.gain:+.1f} points", va="center", fontsize=13,
            fontweight="bold" if r.gain >= 2 else "normal")
ax.set_yticks(range(len(plan)), [f"{k}\n{plan.loc[k, 'share_of_units_pct']:.0f}% of units" for k in plan.index], fontsize=12)
ax.set_ylim(len(plan) - 0.5, -0.5)
ax.set_xlim(52, 82)
ax.set_xticks([55, 60, 65, 70, 75, 80], ["55%", "60%", "65%", "70%", "75%", "80%"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, frameon=False, fontsize=12, handletextpad=0.3, columnspacing=2)
viz.source(fig, "Source: rolling backtest, store and item level. Weeks 3 to 12 are left out because the plan is not known there.")
viz.save(fig, "p4_08_what_the_promotion_plan_adds")

# %% [markdown]
# ## 3. Promoted weeks are still forecast low

# %%
bands = promo_uplift.BANDS
SHORT_BAND = {bands[3]: "Daily sellers", bands[2]: "Most days", bands[1]: "Some days", bands[0]: "Few days"}
lean = pd.DataFrame({SHORT_BAND[b]: {"benchmark": reading(f"Weeks 1 and 2, promoted, {b}").bias_pct["ma13_calendar"],
                                       "champion": reading(f"Weeks 1 and 2, promoted, {b}").bias_pct["lgbm_promotion"]}
                     for b in bands[::-1]}).T
lean.round(1)

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "Promoted weeks are forecast low, most on slower shelves",
    "How far the forecast sits below what sold in promoted weeks 1 and 2. The blue bar is the champion.",
)
ax = fig.add_axes([0.20, 0.08, 0.70, top - 0.08])
for i, (label, r) in enumerate(lean.iterrows()):
    ax.barh(i - 0.19, r.benchmark, height=0.34, color=viz.CONTEXT)
    ax.barh(i + 0.19, r.champion, height=0.34, color=viz.BLUE)
    ax.text(r.benchmark - 1.0, i - 0.19, f"{abs(r.benchmark):.0f}% low", va="center", ha="right", fontsize=11.5, color=viz.INK_SOFT)
    ax.text(r.champion - 1.0, i + 0.19, f"{abs(r.champion):.0f}% low", va="center", ha="right", fontsize=12, fontweight="bold")
ax.text(-1.0, -0.78, "Grey bar: 13 week average with calendar adjustment", ha="right", va="center", fontsize=10.5, color=viz.INK_SOFT)
ax.set_yticks(range(len(lean)), lean.index, fontsize=12.5)
ax.set_ylim(len(lean) - 0.4, -0.95)
ax.set_xlim(-52, 0)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest, store and item level, promoted weeks 1 and 2 where the plan is known.")
viz.save(fig, "p4_09_promoted_weeks_lean_low")

# %% [markdown]
# ## 4. The biggest gap is beyond the plan

# %%
late = fva[fva.reading == "Weeks 3 to 12, promoted"].set_index("layer")
early = fva[fva.reading == "Weeks 1 and 2, promoted"].set_index("layer")
pd.DataFrame({"share_of_units_pct": [late.share_of_units_pct.iloc[0], early.share_of_units_pct.iloc[0]],
              "champion_lean_pct": [late.bias_pct["lgbm_promotion"], early.bias_pct["lgbm_promotion"]]},
             index=["promoted, weeks 3 to 12", "promoted, weeks 1 and 2"]).round(1)

# %%
fig = viz.new_fig(9.5, 5.6)
top = viz.title_block(
    fig,
    "Promotions beyond the two week plan are the biggest gap",
    "Promoted weeks in the backtest, split by whether the forecast knew the plan.",
)
viz.stat_tiles(fig, [("Promoted weeks after week 2, no plan known", [
    (f"{late.share_of_units_pct.iloc[0]:.0f}%", "of all units sell in these weeks"),
    (f"{abs(late.bias_pct['lgbm_promotion']):.0f}% low", "how far the champion leans in these weeks"),
]), ("Promoted weeks 1 and 2, plan known", [
    (f"{early.share_of_units_pct.iloc[0]:.0f}%", "of all units sell in these weeks"),
    (f"{abs(early.bias_pct['lgbm_promotion']):.0f}% low", "how far the champion leans in these weeks"),
])], top=top, bottom=0.10)
viz.source(fig, "Source: rolling backtest, store and item level, 8 forecast dates.")
viz.save(fig, "p4_10_promotions_beyond_the_plan")

# %% [markdown]
# ## 5. The whole table

# %%
table = fva.pivot_table(index="reading", columns="layer", values="accuracy_pct", sort=False)[KEYS].round(1)
table

# %% [markdown]
# ## 6. What a longer promotion calendar is worth
#
# The champion was retrained in the backtest with the plan known 4, 8 and 12 weeks ahead instead of 2.
# Each run assumes promotions go ahead exactly as agreed, so the gains are an upper bound.
# Run `python -m src.plan_visibility` first if `outputs/promo/plan_visibility.csv` is missing.

# %%
vis = pd.read_csv(OUT / "plan_visibility.csv")
promoted = vis[vis.reading == "Weeks 3 to 12, promoted"].set_index("plan_known_weeks")
normal = vis[vis.reading == "Weeks 3 to 12, normal"].set_index("plan_known_weeks")
pd.DataFrame({"promoted weeks lean %": promoted.bias_pct, "normal weeks lean %": normal.bias_pct,
              "all weeks accuracy %": vis[vis.reading == "All weeks"].set_index("plan_known_weeks").accuracy_pct}).round(1)

# %%
weeks_known = list(promoted.index)
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"A longer calendar cuts the low lean from {abs(promoted.bias_pct.iloc[0]):.0f}% to {abs(promoted.bias_pct.iloc[-1]):.0f}%",
    "How far the forecast sat from what sold in weeks 3 to 12, by how many weeks ahead the promotion plan is known. "
    "Promotions are assumed to run as agreed.",
)
ax = fig.add_axes([0.13, 0.14, 0.62, top - 0.14])
ax.axhline(0, color=viz.INK_SOFT, lw=1.2)
ax.plot(weeks_known, promoted.bias_pct, color=viz.BLUE, lw=3.4, marker="o", ms=9)
ax.plot(weeks_known, normal.bias_pct, color=viz.CONTEXT, lw=3, marker="o", ms=8)
for x, y in zip(weeks_known, promoted.bias_pct):
    ax.text(x, y - 1.7, f"{abs(y):.0f}% low", ha="center", va="top", fontsize=11.5, color=viz.BLUE, fontweight="bold")
for x, y in zip(weeks_known, normal.bias_pct):
    ax.text(x, y + 1.0, f"{abs(y):.0f}% high" if y >= 0.5 else "level", ha="center", va="bottom", fontsize=11.5, color=viz.INK_SOFT)
ax.text(1.02, promoted.bias_pct.iloc[-1], "Promoted weeks", transform=ax.get_yaxis_transform(), color=viz.BLUE, fontsize=12.5, fontweight="bold", va="center")
ax.text(1.02, normal.bias_pct.iloc[-1] + 1.2, "Normal weeks", transform=ax.get_yaxis_transform(), color=viz.INK_SOFT, fontsize=12.5, va="center")
ax.set_xticks(weeks_known, [f"{w} weeks" for w in weeks_known])
ax.set_xlim(0.2, 13.0)
ax.set_ylim(-23, 11)
ax.set_yticks([-20, -10, 0, 10], ["20% low", "10% low", "On target", "10% high"])
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 3 backtest retrained with the plan known 2, 4, 8 and 12 weeks ahead. Accuracy over all weeks moves only from 67.0% to 67.8%.")
viz.save(fig, "p4_11_plan_visibility")
