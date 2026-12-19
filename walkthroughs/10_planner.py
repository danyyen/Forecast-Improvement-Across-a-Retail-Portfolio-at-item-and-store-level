# %% [markdown]
# # Phase 4, step 5: who looks at what, and when does a planner's override pay?
#
# Three pieces. The exception queue is built from real forecasts and real rules. The adjustment log is a
# table ready for real overrides, and the data holds none. The simulation is labelled `sim_` throughout,
# because it asks what an override would need to get right and claims nothing about real planners.
#
# Run these first if `outputs/planner` is empty:
#
#     python -m src.planner_queue
#     python -m src.adjustment_log
#     python -m src.planner_sim

# %%
import numpy as np
import pandas as pd

from src import config, viz

OUT = config.OUTPUTS / "planner"
queue = pd.read_csv(OUT / "planner_queue_next2weeks.csv")
coverage = pd.read_csv(OUT / "planner_queue_coverage.csv")
by_reason = pd.read_csv(OUT / "planner_queue_by_reason.csv")
by_treatment = pd.read_csv(OUT / "planner_queue_by_treatment.csv")
sweep = pd.read_csv(OUT / "sim_override_sweep.csv")
even = pd.read_csv(OUT / "sim_break_even.csv")
rule = pd.read_csv(OUT / "sim_rule_correction.csv")
versus = pd.read_csv(OUT / "sim_rule_vs_planner.csv")
N = len(queue)

# %% [markdown]
# ## 1. The queue
#
# Every item gets five exposures in units for the next two weeks: promotion volume, a lift check gap, a
# forecast lean, a new item range and a retire review. Its units at stake are the largest of the five.
# The top 100 go on the list.

# %%
queue.head(10)[["rank", "item_nbr", "family", "treatment", "units_at_stake", "main_reason", "reasons"]]

# %%
at_n = coverage.loc[coverage["items"] == N]
stake, forecast = float(at_n.share_of_units_at_stake_pct.iloc[0]), float(at_n.share_of_forecast_units_pct.iloc[0])
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"{N} items hold {stake:.0f}% of the units at stake",
    f"Share of the units at stake, and of all forecast units, covered by the first items on the list. "
    f"The list is ranked by units at stake for the next two weeks.",
)
ax = fig.add_axes([0.09, 0.13, 0.72, top - 0.13])
ax.plot(coverage["items"], coverage.share_of_units_at_stake_pct, color=viz.BLUE, lw=3)
ax.plot(coverage["items"], coverage.share_of_forecast_units_pct, color=viz.CONTEXT, lw=3)
for y, colour, label in [(stake, viz.BLUE, f"{stake:.0f}% of units at stake"), (forecast, viz.INK_SOFT, f"{forecast:.0f}% of forecast units")]:
    ax.scatter([N], [y], s=110, color=colour, zorder=4, edgecolor=viz.SURFACE, linewidth=1.5)
    ax.text(N + 12, y, label, va="center", fontsize=12.5, fontweight="bold" if colour == viz.BLUE else "normal", color=colour)
ax.axvline(N, color=viz.AXIS, lw=1, zorder=0)
ax.set_xlim(0, coverage["items"].max())
ax.set_ylim(0, 85)
ax.set_xticks([0, 100, 200, 300, 400, 500], ["0", "100 items", "200", "300", "400", "500"])
ax.set_yticks([0, 20, 40, 60, 80], ["0%", "20%", "40%", "60%", "80%"])
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
viz.source(fig, "Source: forecast for 14 and 21 August 2017, promotion split, lift check list and Phase 3 lean list. Units, because the data holds no prices.")
viz.save(fig, "p4_12_queue_coverage")

# %% [markdown]
# ## 2. What puts items on the list

# %%
reasons = queue.main_reason.value_counts()
treat = queue.treatment.value_counts()
reasons, treat

# %%
fig = viz.new_fig(9.5, 4.4)
top = viz.title_block(
    fig,
    f"{reasons.iloc[0]} of the {N} items are there for a big promotion",
    f"The largest reason for each item on the list. {treat.get('Automated, exceptions reviewed', 0)} are items the automation owns "
    f"and {treat.get('Planner owned', 0)} are planner owned items.",
)
ax = fig.add_axes([0.33, 0.10, 0.57, top - 0.10])
labels = {"Big promotion": "Big promotion", "Forecast leans": "Leans the same way each time", "New item": "New item, low confidence",
          "Lift looks off": "Lift looks off", "Retire review": "Retire review"}
for i, (name, n) in enumerate(reasons.items()):
    ax.barh(i, n, color=viz.BLUE if i == 0 else viz.CONTEXT, height=0.6)
    ax.text(n + 1.0, i, f"{n} items", va="center", fontsize=13, fontweight="bold" if i == 0 else "normal")
ax.set_yticks(range(len(reasons)), [labels.get(k, k) for k in reasons.index], fontsize=12)
ax.set_ylim(len(reasons) - 0.5, -0.5)
ax.set_xlim(0, reasons.max() * 1.25)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: the top 100 items on the planner queue for the weeks starting 14 and 21 August 2017.")
viz.save(fig, "p4_13_queue_reasons")

# %% [markdown]
# ## 3. Simulation: how often must an override be right?
#
# Every figure below is simulated. An override is a fixed size change to a forecast. A planner who moves it
# the right way a share of the time sits on a straight line between "always right" and "always wrong".

# %%
promoted = even[even.population == "Weeks 1 and 2, promoted"].set_index("sim_override_size_pct")
promoted[["share_of_units_pct", "wape_now_pct", "sim_break_even_hit_rate_pct", "sim_ceiling_points"]].round(1)

# %%
lines = sweep[sweep.population == "Weeks 1 and 2, promoted"]
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"A 20% override must be right {promoted.loc[20.0, 'sim_break_even_hit_rate_pct']:.0f}% of the time to pay",
    "Simulated change in accuracy, in points, in promoted weeks 1 and 2, by how often the planner moves the forecast the right way.",
)
ax = fig.add_axes([0.14, 0.13, 0.57, top - 0.13])
label_y = {20.0: 7.5, 10.0: 5.5, 30.0: 3.5}
for size in (10.0, 20.0, 30.0):
    d = lines[lines.sim_override_size_pct == size]
    colour = viz.BLUE if size == 20.0 else viz.CONTEXT
    ax.plot(d.sim_hit_rate_pct, d.sim_accuracy_change_points, color=colour, lw=3.2 if size == 20.0 else 2.4)
    be = promoted.loc[size, "sim_break_even_hit_rate_pct"]
    ax.scatter([be], [0], s=90, color=colour, zorder=4, edgecolor=viz.SURFACE, linewidth=1.5)
    ax.text(d.sim_hit_rate_pct.iloc[-1] + 1.5, label_y[size], f"{size:.0f}% override pays above {be:.0f}%",
            va="center", fontsize=11.5, color=colour if size == 20.0 else viz.INK_SOFT, fontweight="bold" if size == 20.0 else "normal")
ax.axhline(0, color=viz.INK_SOFT, lw=1)
ax.set_xlim(50, 100)
ax.set_xticks([50, 60, 70, 80, 90, 100], ["50%", "60%", "70%", "80%", "90%", "100%"])
ax.set_yticks([-6, -3, 0, 3, 6], ["6 worse", "3 worse", "No change", "3 better", "6 better"])
ax.set_ylim(-9.2, 8.6)
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
viz.source(fig, "Source: simulation on the Phase 3 backtest. No real planner data exists. The hit rate is how often an override moves toward what sold.")
viz.save(fig, "p4_14_override_break_even")

# %% [markdown]
# ## 4. A blanket rule against simulated planners

# %%
rule.round(2)

# %%
versus.round(2)

# %%
rule_gain = float(versus.loc[versus.approach.str.startswith("Rule"), "gain_points"].iloc[0])
order = [a for a in versus.approach if a.startswith("sim_")] + [a for a in versus.approach if a.startswith("Rule")]
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(
    fig,
    f"A blanket rule to fix the low lean loses {abs(rule_gain):.1f} points",
    "Accuracy change in promoted weeks 1 and 2 on the last four forecast dates. The rule is learned on the first four. "
    "Simulated planners use a 20% override.",
)
ax = fig.add_axes([0.05, 0.22, 0.90, top - 0.22])
vals = [float(versus.loc[versus.approach == a, "gain_points"].iloc[0]) for a in order]
names = ["Simulated planner\nright 60% of the time", "Simulated planner\nright 70%", "Simulated planner\nright 80%", "Blanket rule\nlearned early"]
ax.bar(range(len(vals)), vals, width=0.5, color=[viz.BLUE if a.startswith("Rule") else viz.CONTEXT for a in order])
for i, v in enumerate(vals):
    label = f"{abs(v):.1f} points {'better' if v >= 0 else 'worse'}"
    ax.text(i, v + (0.25 if v >= 0 else -0.25), label, ha="center", va="bottom" if v >= 0 else "top", fontsize=12.5, fontweight="bold")
ax.axhline(0, color=viz.AXIS, lw=1)
ax.set_xticks(range(len(vals)), names, fontsize=12)
ax.set_ylim(min(vals) * 1.45, max(max(vals) * 2.2, 2.5))
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
viz.source(fig, "Source: simulation on the Phase 3 backtest, 47,134 promoted series weeks on the last four forecast dates. No real planner data exists.")
viz.save(fig, "p4_15_rule_versus_planner")
