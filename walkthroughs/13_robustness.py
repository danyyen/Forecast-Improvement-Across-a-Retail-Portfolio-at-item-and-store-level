# %% [markdown]
# # Robustness checks: better forecast scores, order lots and how much the simulated inputs matter
#
# Four questions a careful reader asks after Phases 3 to 6.
#
# 1. Does the champion also win when slow sellers count as much as big sellers? (scaled error)
# 2. Does a better forecast give a tighter range for the same coverage? (range scores)
# 3. What changes if orders must come in whole lots? (order rules)
# 4. Do the five recommendations survive if the simulated inputs are wrong? (sensitivity)
#
# Run these first if the tables are missing:
#
#     python -m src.forecast_scores
#     python -m src.order_rules
#     python -m src.sop_sensitivity

# %%
import numpy as np
import pandas as pd

from src import config, viz

PROFILE = config.OUTPUTS / "profile"
INV = config.OUTPUTS / "inventory"
SOP = config.OUTPUTS / "sop"

# %% [markdown]
# ## 1. Scaled error by kind of demand

# %%
scaled = pd.read_csv(PROFILE / "forecast_scores_scaled.csv")
pivot = scaled.pivot(index="kind_of_demand", columns="method", values="scaled_error_mase")
pivot.round(2)

# %%
BENCH, CHAMP = "Benchmark: 13 week average with calendar", "Champion: machine learning"
SLOW = ["Croston, for slow sellers", "TSB, for slow sellers"]
kinds = ["steady", "variable", "occasional", "lumpy"]
labels = {"steady": "Steady", "variable": "Variable", "occasional": "Occasional", "lumpy": "Lumpy"}
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(fig, "Machine learning loses to simple methods on slow sellers",
                      "Scaled error by kind of demand. A score of 1 means a miss as large as the series' usual week to week move. Lower is better.")
ax = fig.add_axes([0.06, 0.14, 0.90, top - 0.14])
for j, k in enumerate(kinds):
    b = pivot.loc[k, BENCH]
    s_name = min(SLOW, key=lambda n: pivot.loc[k, n])
    s = pivot.loc[k, s_name]
    c = pivot.loc[k, CHAMP]
    for off, v, colour, bold in [(-0.27, b, viz.CONTEXT, False), (0.0, s, viz.INK_SOFT, False), (0.27, c, viz.BLUE, True)]:
        ax.bar(j + off, v, width=0.24, color=colour)
        ax.text(j + off, v + 0.05, f"{v:.2f}", ha="center", fontsize=12 if bold else 11.5, fontweight="bold" if bold else "normal",
                color=viz.BLUE if bold else viz.INK)
ax.set_xticks(range(4), [labels[k] for k in kinds], fontsize=13)
ax.set_xlim(-0.6, 3.6)
ax.set_ylim(0, 3.6)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=viz.CONTEXT, label="13 week average with calendar"), Patch(color=viz.INK_SOFT, label="Best of Croston and TSB"),
                   Patch(color=viz.BLUE, label="Machine learning champion")], loc="upper left", frameon=False, fontsize=11.5)
viz.source(fig, "Source: rolling backtest, 650 items, 8 forecast dates, 2.3 million scored weeks. Each series is scaled by its own week to week move.")
viz.save(fig, "p3_15_scaled_error_by_kind")

# %% [markdown]
# ## 2. Range sharpness

# %%
ranges = pd.read_csv(PROFILE / "forecast_scores_ranges.csv")
ranges.round(3)

# %%
fig = viz.new_fig(9.5, 5.2)
top = viz.title_block(fig, "The better forecast also gives a tighter range",
                      "Width of the low to high range as a share of units sold, for ranges that held about 82% of outcomes. Narrower is better.")
ax = fig.add_axes([0.08, 0.14, 0.86, top - 0.14])
levels = ["One item in one store", "One item, stores added up"]
for j, lev in enumerate(levels):
    for k, (name, colour) in enumerate([(BENCH, viz.CONTEXT), (CHAMP, viz.BLUE)]):
        r = ranges[(ranges.level == lev) & (ranges.method == name)].iloc[0]
        x = j + (k - 0.5) * 0.36
        ax.bar(x, r.range_width_pct_of_units, width=0.32, color=colour)
        ax.text(x, r.range_width_pct_of_units + 3, f"{r.range_width_pct_of_units:.0f}%", ha="center", fontsize=14, fontweight="bold")
        ax.text(x, r.range_width_pct_of_units / 2, f"held\n{100 * r.share_inside_range:.0f}%", ha="center", va="center", fontsize=11,
                color=viz.SURFACE, fontweight="bold")
ax.set_xticks(range(2), levels, fontsize=13)
ax.set_xlim(-0.6, 1.6)
ax.set_ylim(0, 175)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=viz.CONTEXT, label="13 week average with calendar"), Patch(color=viz.BLUE, label="Machine learning champion")],
          loc="upper right", frameon=False, fontsize=11.5)
viz.source(fig, "Source: rolling backtest. Ranges set on the first five dates and judged on the last three. Width is volume weighted.")
viz.save(fig, "p3_16_range_sharpness")

# %% [markdown]
# ## 3. Orders in whole lots

# %%
lots = pd.read_csv(INV / "order_lot_test.csv")
lots.round(2)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(fig, "Whole lot ordering trades fewer orders for more stock",
                      "Average stock in weeks of cover for the same safety stock and the same 500 futures. A lot is a number of weeks of the item's average forecast.")
ax = fig.add_axes([0.06, 0.17, 0.90, top - 0.17])
for i, r in lots.iterrows():
    ax.bar(i, r.average_stock_weeks_of_cover, width=0.55, color=viz.BLUE if r.lot_weeks_of_forecast == 1.0 else viz.CONTEXT)
    ax.text(i, r.average_stock_weeks_of_cover + 0.06, f"{r.average_stock_weeks_of_cover + 1e-9:.2f}", ha="center", fontsize=14, fontweight="bold")
    ax.text(i, r.average_stock_weeks_of_cover / 2, f"{r.fill_rate_pct:.1f}%\nfilled", ha="center", va="center", fontsize=11.5, color=viz.SURFACE, fontweight="bold")
names = ["Any size", "Half a week", "One week", "Two weeks", "Four weeks"]
ax.set_xticks(range(5), [f"{n}\n{o:.1f} orders" for n, o in zip(names, lots.orders_per_item_12_weeks)], fontsize=12)
ax.set_xlim(-0.6, 4.6)
ax.set_ylim(0, 3.2)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 5 simulation. Lead times, late deliveries and starting stock are simulated (sim_). Orders are per item over 12 weeks.")
viz.save(fig, "p5_13_order_lots")

# %% [markdown]
# ## 4. Sensitivity of the simulated inputs

# %%
sens = pd.read_csv(SOP / "sensitivity_summary.csv").set_index("setting")
sens[["stock_per_unit_won_back_95_to_99", "share_of_loss_from_late_deliveries_pct", "points_lost_per_week_of_delay",
      "queue_plus_top50_share_of_lost_pct"]].round(2)

# %%
order = ["Late deliveries x0.5", "Late deliveries x1", "Late deliveries x1.5", "Late deliveries x2", "Lead times -1 week", "Lead times +1 week",
         "Starting stock x0.5", "Starting stock x1.5"]
short = {"Late deliveries x0.5": "Half as many late deliveries", "Late deliveries x1": "As simulated (base case)", "Late deliveries x1.5": "50% more late deliveries",
         "Late deliveries x2": "Twice as many late deliveries", "Lead times -1 week": "Lead times 1 week shorter", "Lead times +1 week": "Lead times 1 week longer",
         "Starting stock x0.5": "Half the starting stock", "Starting stock x1.5": "50% more starting stock"}
fig = viz.new_fig(9.5, 6.2)
top = viz.title_block(fig, "A 99% target costs 1.1 to 3.5 units of stock per unit won back",
                      "Stock held on average over the 12 weeks for each unit of sales won back by going from a 95% to a 99% target, with one simulated input moved at a time.", wrap=60)
ax = fig.add_axes([0.34, 0.15, 0.60, top - 0.15])
for i, k in enumerate(order):
    v = sens.loc[k, "stock_per_unit_won_back_95_to_99"]
    base = k == "Late deliveries x1"
    ax.hlines(i, 0, v, color=viz.BLUE if base else viz.CONTEXT, lw=2, alpha=0.55)
    ax.scatter([v], [i], s=150, color=viz.BLUE if base else viz.CONTEXT, zorder=3, edgecolor=viz.SURFACE, linewidth=2)
    ax.text(v + 0.12, i, f"{v:.1f}", va="center", fontsize=12.5, fontweight="bold" if base else "normal", color=viz.BLUE if base else viz.INK)
ax.set_yticks(range(len(order)), [short[k] for k in order], fontsize=11.5)
ax.set_ylim(len(order) - 0.4, -0.6)
ax.set_xlim(0, 4.5)
ax.set_xticks([0, 1, 2, 3, 4])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
ax.set_xlabel("Units of stock held on average for each unit of sales won back", fontsize=11, color=viz.INK_SOFT)
viz.source(fig, "Source: Phase 5 simulation rerun with one input moved at a time, same 500 futures. Lead times, late deliveries and starting stock are simulated (sim_).")
viz.save(fig, "p6_11_sensitivity_of_simulated_inputs")
