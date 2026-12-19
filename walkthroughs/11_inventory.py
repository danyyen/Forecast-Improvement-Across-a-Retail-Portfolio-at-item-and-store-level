# %% [markdown]
# # Phase 5: how much stock, where will it run out, and what if things change?
#
# The forecast becomes stock here. The unit is the account's stock of an item, in units and in weeks of cover,
# because the data holds no prices. Lead times, late deliveries and starting stock are simulated (`sim_`) and
# listed in `outputs/inventory/sim_assumptions.csv`. Everything else comes from the real backtest.
#
# Run these first if `outputs/inventory` is empty:
#
#     python -m src.safety_stock
#     python -m src.calendar_value
#     python -m src.inventory_sim

# %%
import numpy as np
import pandas as pd

from src import config, viz

OUT = config.OUTPUTS / "inventory"
curve = pd.read_csv(OUT / "service_curve.csv")
validation = pd.read_csv(OUT / "service_validation.csv")
factors = pd.read_csv(OUT / "safety_factors.csv")
coverage = pd.read_csv(OUT / "range_coverage_by_promotion.csv")
summary = pd.read_csv(OUT / "scenario_summary.csv")
by_week = pd.read_csv(OUT / "scenario_by_week.csv")
risk = pd.read_csv(OUT / "stockout_risk_by_item.csv")
example = pd.read_csv(OUT / "example_item_projection.csv")
calendar_net = pd.read_csv(OUT / "calendar_value_net.csv")
BASE = "Base case"
sc = summary.set_index("scenario")


def k(x: float) -> str:
    return f"{x / 1000:,.0f}k" if abs(x) < 1e6 else f"{x / 1e6:,.1f}M"


# %% [markdown]
# ## 1. How much safety stock? Service against stock
#
# Safety stock is the buffer held on top of the forecast. The more of it, the less often an item runs out, with
# diminishing returns. Every point on the line was scored on forecast dates the rule had not seen.

# %%
flat = curve[curve.target.notna()].copy()
cols = ["target", "cycle_service", "fill_rate", "cover_weeks"]
flat[cols].round(3)

# %%
at = flat.set_index("target")
ratio = at.loc[0.99, "cover_weeks"] / at.loc[0.95, "cover_weeks"]
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"A 99% target needs {ratio:.1f} times the stock of 95%",
    "Safety stock in weeks of average demand against the share of replenishment windows with no stockout, "
    "on forecast dates the rule had not seen.",
)
ax = fig.add_axes([0.10, 0.13, 0.80, top - 0.13])
ax.plot(flat.cover_weeks, 100 * flat.cycle_service, color=viz.CONTEXT, lw=3, zorder=1)
placing = {0.90: (0.07, -1.3, "left", "top"), 0.95: (0.07, -1.3, "left", "top"), 0.98: (0.07, -1.5, "left", "top"), 0.99: (0.0, 1.0, "center", "bottom")}
for target in (0.90, 0.95, 0.98, 0.99):
    r = at.loc[target]
    chosen = target == 0.95
    ax.scatter([r.cover_weeks], [100 * r.cycle_service], s=190 if chosen else 120, color=viz.BLUE if chosen else viz.INK_SOFT, zorder=3,
               edgecolor=viz.SURFACE, linewidth=2)
    dx, dy, ha, va = placing[target]
    ax.text(r.cover_weeks + dx, 100 * r.cycle_service + dy, f"{target:.0%} target: {r.cover_weeks:.1f} weeks of stock\n{100 * r.fill_rate:.1f}% of units filled",
            va=va, ha=ha, fontsize=11.5, color=viz.BLUE if chosen else viz.INK_SOFT, fontweight="bold" if chosen else "normal")
ax.set_xlim(0.4, 3.4)
ax.set_ylim(80, 104)
ax.set_xticks([0.5, 1, 1.5, 2, 2.5, 3], ["0.5", "1", "1.5", "2", "2.5", "3 weeks"])
ax.set_yticks([85, 90, 95, 100], ["85%", "90%", "95%", "100%"])
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 3 backtest, 27,611 item forecasts. Each date is judged by a rule learned on the other seven. The blue point is the recommended target.")
viz.save(fig, "p5_01_service_vs_stock")

# %% [markdown]
# ## 2. Promoted weeks need more safety stock

# %%
three = factors[(factors.window_weeks == 3)]
three.pivot(index="xyz", columns="promotion_known", values="extra_stock_pct").round(0)

# %%
names = {"X": "Steady items", "Y": "Variable items", "Z": "Lumpy items"}
piv = three.pivot(index="xyz", columns="promotion_known", values="extra_stock_pct")
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Promoted weeks need {piv.loc['Y', True] / piv.loc['Y', False]:.0f} times the stock on variable items",
    "Extra stock held on top of the forecast for a 3 week window, as a share of that forecast, for a 95% service level.",
)
ax = fig.add_axes([0.10, 0.17, 0.84, top - 0.17])
x = np.arange(3)
for j, (flag, colour, label) in enumerate([(False, viz.CONTEXT, "Normal weeks"), (True, viz.BLUE, "A promotion is known")]):
    vals = [piv.loc[g, flag] for g in ["X", "Y", "Z"]]
    ax.bar(x + (j - 0.5) * 0.36, vals, width=0.34, color=colour, label=label)
    for xi, v in zip(x, vals):
        ax.text(xi + (j - 0.5) * 0.36, v + 4, f"{v:.0f}%", ha="center", va="bottom", fontsize=12.5, fontweight="bold" if flag else "normal",
                color=viz.INK if flag else viz.INK_SOFT)
ax.set_xticks(x, [names[g] for g in ["X", "Y", "Z"]], fontsize=12.5)
ax.set_ylim(0, piv.to_numpy().max() * 1.25)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
ax.legend(loc="upper left", frameon=False, fontsize=12)
viz.source(fig, "Source: Phase 3 backtest, item level, 8 forecast dates. A promotion is known when 20% of an item's stores run one in the next two weeks.")
viz.save(fig, "p5_02_promotion_needs_more_stock")

# %% [markdown]
# ## 3. Does the allowance for promotions work?

# %%
promoted_rows = validation[validation.window == "promoted window"]
promoted_rows.pivot(index="abc", columns="allowance_for_promotion", values="cycle_service").round(3)

# %%
fig = viz.new_fig(9.5, 4.8)
top = viz.title_block(
    fig,
    "Allowing for promotions lifts service toward target",
    "Share of promoted windows with no stockout by importance class, against the 95% target, on forecast dates the rule had not seen.",
)
ax = fig.add_axes([0.14, 0.15, 0.68, top - 0.15])
classes = ["A", "B", "C"]
piv = promoted_rows.pivot(index="abc", columns="allowance_for_promotion", values="cycle_service")
for i, c in enumerate(classes):
    without, with_ = 100 * piv.loc[c, "without"], 100 * piv.loc[c, "with"]
    ax.hlines(i, without, with_, color=viz.AXIS, lw=3, zorder=1)
    ax.scatter([without], [i], s=170, color=viz.CONTEXT, zorder=3, edgecolor=viz.SURFACE, linewidth=1.5, label="Without the allowance" if i == 0 else None)
    ax.scatter([with_], [i], s=190, color=viz.BLUE, zorder=4, edgecolor=viz.SURFACE, linewidth=1.5, label="With the allowance" if i == 0 else None)
    ax.text(without - 0.35, i, f"{with_ - without:+.1f} points", va="center", ha="right", fontsize=12.5, fontweight="bold")
ax.axvline(95, color=viz.INK_SOFT, lw=1.2, ls="--")
ax.text(95.05, -0.62, "target 95%", fontsize=11, color=viz.INK_SOFT, va="center")
ax.set_yticks(range(3), [f"Class {c} items" for c in classes], fontsize=12.5)
ax.set_ylim(2.5, -0.85)
ax.set_xlim(86, 98)
ax.set_xticks([86, 88, 90, 92, 94, 96, 98], ["86%", "88%", "90%", "92%", "94%", "96%", "98%"])
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
ax.legend(loc="lower left", frameon=False, fontsize=11.5, handletextpad=0.3)
viz.source(fig, "Source: Phase 3 backtest, leave one forecast date out. Promoted windows only.")
viz.save(fig, "p5_03_service_in_promoted_windows")

# %% [markdown]
# ## 4. Does the Phase 3 planning range hold in promoted weeks?

# %%
coverage.round(1)

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "One in five promoted weeks past the plan tops the range",
    "Share of item weeks that sold above the top of the planning range. Promotions are known only for weeks 1 and 2.",
)
ax = fig.add_axes([0.08, 0.18, 0.86, top - 0.18])
labels = ["Weeks 1 and 2\nnormal", "Weeks 1 and 2\npromoted", "Weeks 3 to 12\nnormal", "Weeks 3 to 12\npromoted"]
order = [("Weeks 1 and 2", False), ("Weeks 1 and 2", True), ("Weeks 3 to 12", False), ("Weeks 3 to 12", True)]
vals = [float(coverage[(coverage.weeks == w) & (coverage.promoted == p)].above_range_pct.iloc[0]) for w, p in order]
ax.bar(range(4), vals, width=0.5, color=[viz.CONTEXT, viz.CONTEXT, viz.CONTEXT, viz.BLUE])
for i, v in enumerate(vals):
    ax.text(i, v + 0.6, f"{v:.0f}%", ha="center", va="bottom", fontsize=14, fontweight="bold" if i == 3 else "normal")
ax.set_xticks(range(4), labels, fontsize=12)
ax.set_ylim(0, max(vals) * 1.25)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
viz.source(fig, "Source: Phase 3 backtest at item level. A range that held would be beaten about 10% of the time. Promoted: 20% of stores run a promotion.")
viz.save(fig, "p5_04_range_misses_promoted_weeks")

# %% [markdown]
# ## 5. Where will we run out of stock?
#
# The next 12 weeks are played forward 500 times for each of 3,859 items. Lead times, late deliveries and starting
# stock are simulated. Demand is the forecast times a real historical error.

# %%
summary[["kind", "scenario", "fill_rate_pct", "lost_units_pct_of_demand", "average_chance_of_a_stockout_in_a_week_pct", "average_stock_weeks_of_cover"]].round(2)

# %%
err, start, base = (sc.loc["Demand error only", "lost_units_pct_of_demand"], sc.loc["Plus a simulated starting stock", "lost_units_pct_of_demand"],
                    sc.loc[BASE, "lost_units_pct_of_demand"])
late_share = (base - start) / base
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Simulated late deliveries cause {late_share:.0%} of the lost sales",
    "Demand that stock could not meet over the next 12 weeks, as a share of demand, adding one cause at a time.",
)
ax = fig.add_axes([0.06, 0.18, 0.88, top - 0.18])
vals = [err, start, base]
ax.bar(range(3), vals, width=0.5, color=[viz.CONTEXT, viz.CONTEXT, viz.BLUE])
for i, v in enumerate(vals):
    ax.text(i, v + 0.15, f"{v:.1f}%", ha="center", va="bottom", fontsize=15, fontweight="bold" if i == 2 else "normal")
ax.text(2, base / 2, f"+{base - start:.1f} points\nfrom late\ndeliveries", ha="center", va="center", fontsize=12, color="white", fontweight="bold")
ax.set_xticks(range(3), ["Demand error alone", "Plus a simulated\nstarting stock", "Plus simulated\nlate deliveries"], fontsize=12.5)
ax.set_ylim(0, base * 1.2)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
viz.source(fig, "Source: simulation of 3,859 items, 500 futures each. Lead times, starting stock and late deliveries are simulated (sim_). Demand error is real.")
viz.save(fig, "p5_05_where_lost_sales_come_from")

# %%
weeks = by_week[by_week.scenario.isin([BASE, "Demand error only"])].pivot(index="week", columns="scenario", values="share_of_items_short_pct")
weeks.round(1)

# %%
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    "Stockout risk builds through the first month",
    "Share of items short in each of the next 12 weeks. The grey line is what demand error alone would cause at a 95% service level.",
)
ax = fig.add_axes([0.09, 0.14, 0.74, top - 0.14])
ax.plot(weeks.index, weeks[BASE], color=viz.BLUE, lw=3.4, marker="o", ms=8)
ax.plot(weeks.index, weeks["Demand error only"], color=viz.CONTEXT, lw=3, marker="o", ms=6)
ax.text(12.3, weeks[BASE].iloc[-1], "With simulated\nlate deliveries", color=viz.BLUE, fontsize=12, fontweight="bold", va="center")
ax.text(12.3, weeks["Demand error only"].iloc[-1], "Demand error\nalone", color=viz.INK_SOFT, fontsize=12, va="center")
ax.set_xlim(0.6, 12.4)
ax.set_ylim(0, max(weeks[BASE].max() * 1.2, 18))
ax.set_xticks([1, 2, 3, 4, 6, 8, 10, 12], ["Week 1", "2", "3", "4", "6", "8", "10", "12"])
ax.set_yticks([0, 5, 10, 15], ["0%", "5%", "10%", "15%"])
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
viz.source(fig, "Source: simulation of 3,859 items from the forecast date of 7 August 2017. Weeks 1 and 2 lean on the simulated stock already on hand and on the way.")
viz.save(fig, "p5_06_stockout_risk_by_week")

# %%
fam = risk.groupby("family").agg(items=("item_nbr", "size"), lost=("expected_lost_units", "sum"), demand=("forecast_12_weeks", "sum")).reset_index()
fam["lost_pct"] = 100 * fam.lost / fam.demand
top8 = fam.sort_values("lost", ascending=False).head(8).reset_index(drop=True)
top2_share = top8.lost.iloc[:2].sum() / fam.lost.sum()
top8.round(1)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"{top8.family.iloc[0]} and {top8.family.iloc[1].lower()} hold {top2_share:.0%} of the lost units",
    "Expected units short over the next 12 weeks, by category, with each category's lost units as a share of its demand.",
)
ax = fig.add_axes([0.20, 0.08, 0.62, top - 0.08])
for i, r in top8.iterrows():
    ax.barh(i, r.lost, color=viz.BLUE if i < 2 else viz.CONTEXT, height=0.62)
    ax.text(r.lost + top8.lost.max() * 0.02, i, f"{k(r.lost)}  ({r.lost_pct:.0f}% of demand)", va="center", fontsize=11.5, fontweight="bold" if i < 2 else "normal")
ax.set_yticks(range(len(top8)), top8.family, fontsize=12)
ax.set_ylim(len(top8) - 0.5, -0.5)
ax.set_xlim(0, top8.lost.max() * 1.85)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: simulation of 3,859 items, 500 futures each, base case. Units, because the data holds no prices.")
viz.save(fig, "p5_07_lost_units_by_category")

# %%
twelve = risk.head(12).copy()
on_queue = int(twelve.planner_queue_rank.notna().sum())
rows = []
for _, r in twelve.iterrows():
    rows.append([f"{int(r.item_nbr)}", r.family, f"{r.abc}, {r.xyz}", f"{int(r.sim_lead_time_weeks)} wk", "Yes" if r.promotion_known else "No",
                 f"{r.expected_lost_units:,.0f}", f"{r.lost_units_pct_of_demand:.0f}%", f"{100 * r.chance_of_any_stockout:.0f}%",
                 "" if pd.isna(r.planner_queue_rank) else f"Rank {int(r.planner_queue_rank)}"])
fig = viz.table_figure(
    f"{on_queue} of the 12 items most at risk are on the planner queue",
    "Items ranked by expected units short over the next 12 weeks. The queue is the Phase 4 list for the next two weeks.",
    ["Item", "Category", "Class", "Sim. lead time", "Promotion known", "Units short", "Share of its demand", "Chance of any stockout", "Planner queue"],
    rows, widths=[0.95, 1.55, 0.7, 0.8, 1.2, 0.9, 0.95, 1.05, 1.0], font=10.5, emphasis_col=5,
    source_text="Source: simulation of 3,859 items, base case. Class is importance (A, B, C) then variability (X steady, Y variable, Z lumpy). Lead time is simulated.",
)
viz.save(fig, "p5_08_items_most_at_risk")

# %%
row = example.iloc[0]
peak = float(example.chance_of_stockout.max())
typical = float(example.chance_of_stockout.iloc[2:].median())
words = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
one_in = words.get(int(round(1 / typical)), f"{1 / typical:.0f}")
fig = viz.new_fig(9.5, 6.0)
top = viz.title_block(
    fig,
    f"One promoted item: each week from week 3, one future in {one_in} runs out",
    f"Item {int(row.item_nbr)} ({row.family.lower()}) in 2,000 simulated futures. The band holds the middle 80% of stock left at each week's end.",
)
ax = fig.add_axes([0.09, 0.33, 0.86, top - 0.33])
w = example.week
ax.fill_between(w, example.stock_p10, example.stock_p90, color=viz.BLUE, alpha=0.18, lw=0)
ax.plot(w, example.stock_p50, color=viz.BLUE, lw=3.2, label="Stock left, typical future")
ax.plot(w, example.forecast, color=viz.CONTEXT, lw=2.6, ls="--", label="Forecast demand")
ax.set_xlim(0.7, 12.3)
ax.set_ylim(0, example.stock_p90.max() * 1.1)
ax.set_xticks(range(1, 13), [""] * 12)
ax.yaxis.set_major_formatter(lambda v, _: f"{v / 1000:,.0f}k")
ax.grid(axis="y", visible=True)
ax.grid(axis="x", visible=False)
ax.tick_params(length=0)
ax.legend(loc="upper right", frameon=False, fontsize=11.5)
bx = fig.add_axes([0.09, 0.12, 0.86, 0.15])
bx.bar(w, 100 * example.chance_of_stockout, width=0.55, color=viz.ORANGE)
for wk, p in zip(w, example.chance_of_stockout):
    bx.text(wk, 100 * p + 0.6, f"{100 * p:.0f}%", ha="center", va="bottom", fontsize=10.5, color=viz.INK_SOFT)
bx.set_xlim(0.7, 12.3)
bx.set_ylim(0, 100 * peak * 1.5)
bx.set_xticks(range(1, 13), [f"{i}" if i > 1 else "Week 1" for i in range(1, 13)], fontsize=10.5)
bx.set_yticks([])
for side in ("top", "right", "left"):
    bx.spines[side].set_visible(False)
bx.tick_params(length=0)
bx.text(0.0, 1.0, "Chance of running out that week", transform=bx.transAxes, fontsize=11, color=viz.ORANGE, va="bottom", fontweight="bold")
viz.source(fig, "Source: simulation, base case. Lead time, late deliveries and starting stock are simulated (sim_). Units.")
viz.save(fig, "p5_09_one_item_projection")

# %% [markdown]
# ## 6. What if demand rises 20%, or lead times lengthen?

# %%
scen = summary[summary.kind == "scenario"].copy()
scen[["scenario", "fill_rate_pct", "lost_units_pct_of_demand", "safety_stock_units", "average_stock_weeks_of_cover"]].round(2)

# %%
order = ["Base case", "Demand 20% higher, noticed after 2 weeks", "Demand 20% higher, not noticed", "Lead times 1 week longer, planned for",
         "Lead times 1 week longer, not planned for", "Lead times 2 weeks longer, planned for", "Lead times 2 weeks longer, not planned for"]
labels = {"Base case": "Base case", "Demand 20% higher, noticed after 2 weeks": "Demand 20% higher,\nnoticed after 2 weeks",
          "Demand 20% higher, not noticed": "Demand 20% higher,\nnot noticed",
          "Lead times 1 week longer, planned for": "Lead times 1 week longer,\nplanned for",
          "Lead times 1 week longer, not planned for": "Lead times 1 week longer,\nnot planned for",
          "Lead times 2 weeks longer, planned for": "Lead times 2 weeks longer,\nplanned for",
          "Lead times 2 weeks longer, not planned for": "Lead times 2 weeks longer,\nnot planned for"}
worst = sc.loc["Lead times 2 weeks longer, not planned for"]
fig = viz.new_fig(9.5, 5.8)
top = viz.title_block(
    fig,
    f"Lead times 2 weeks longer, unplanned, lose {worst.lost_units_pct_of_demand:.0f}% of demand",
    "Demand that stock could not meet over the next 12 weeks, as a share of demand. The base case is 7.6%.".replace("7.6", f"{sc.loc[BASE, 'lost_units_pct_of_demand']:.1f}"),
)
ax = fig.add_axes([0.30, 0.07, 0.62, top - 0.07])
for i, name in enumerate(order):
    v = sc.loc[name, "lost_units_pct_of_demand"]
    colour = viz.BLUE if name == "Lead times 2 weeks longer, not planned for" else (viz.INK_SOFT if name == BASE else viz.CONTEXT)
    ax.barh(i, v, color=colour, height=0.62)
    ax.text(v + 0.6, i, f"{v:.1f}%", va="center", fontsize=12.5, fontweight="bold" if colour == viz.BLUE else "normal")
ax.set_yticks(range(len(order)), [labels[o] for o in order], fontsize=11.5)
ax.set_ylim(len(order) - 0.5, -0.5)
ax.set_xlim(0, worst.lost_units_pct_of_demand * 1.18)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: simulation, same 500 futures in every scenario. Lead times and late deliveries are simulated (sim_). Planned for means the order policy knows.")
viz.save(fig, "p5_10_scenarios_lost_sales")

# %%
plan = ["Base case", "Lead times 1 week longer, planned for", "Lead times 2 weeks longer, planned for"]
labels2 = ["Lead times\nas they are", "1 week longer,\nplanned for", "2 weeks longer,\nplanned for"]
ratio = sc.loc[plan[2], "safety_stock_units"] / sc.loc[plan[0], "safety_stock_units"]
fig = viz.new_fig(9.5, 5.0)
top = viz.title_block(
    fig,
    f"Planning for lead times 2 weeks longer needs {ratio:.1f} times the safety stock",
    "Safety stock at the forecast date, in units, and the share of demand filled over the next 12 weeks.",
)
ax = fig.add_axes([0.06, 0.18, 0.88, top - 0.18])
vals = [sc.loc[p, "safety_stock_units"] for p in plan]
ax.bar(range(3), vals, width=0.5, color=[viz.CONTEXT, viz.CONTEXT, viz.BLUE])
for i, (p, v) in enumerate(zip(plan, vals)):
    ax.text(i, v + max(vals) * 0.02, f"{k(v)} units", ha="center", va="bottom", fontsize=14, fontweight="bold" if i == 2 else "normal")
    ax.text(i, v / 2, f"{sc.loc[p, 'fill_rate_pct']:.1f}%\nfilled", ha="center", va="center", fontsize=12.5, color="white", fontweight="bold")
ax.set_xticks(range(3), labels2, fontsize=12.5)
ax.set_ylim(0, max(vals) * 1.15)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
viz.source(fig, "Source: simulation of 3,859 items. Without planning for it, the same lead times fill 80.7% and 68.3% (previous chart).")
viz.save(fig, "p5_11_cost_of_longer_lead_times")

# %% [markdown]
# ## 7. What is a longer promotion calendar worth in stock?

# %%
calendar_net.round(1)

# %%
sel = calendar_net[(calendar_net.plan_known_weeks > 2) & calendar_net.window_weeks.isin([3, 5])]
fig = viz.new_fig(9.5, 5.0)
five_best = float(sel.net_saving_vs_two_weeks_pct.max())
three_best = float(sel.net_saving_vs_two_weeks_pct.min())
top = viz.title_block(
    fig,
    f"A longer calendar cuts safety stock {three_best:.0f}% to {five_best:.0f}%",
    "Safety stock needed for the same 95% service against a calendar known 2 weeks ahead. The gain appears once the calendar reaches past the lead time.",
)
ax = fig.add_axes([0.08, 0.18, 0.86, top - 0.18])
x = np.arange(3)
for j, (win, colour, label) in enumerate([(3, viz.CONTEXT, "3 week window (2 week lead time)"), (5, viz.BLUE, "5 week window (4 week lead time)")]):
    vals = [float(sel[(sel.window_weeks == win) & (sel.plan_known_weeks == kk)].net_saving_vs_two_weeks_pct.iloc[0]) for kk in (4, 8, 12)]
    ax.bar(x + (j - 0.5) * 0.36, vals, width=0.34, color=colour, label=label)
    for xi, v in zip(x, vals):
        ax.text(xi + (j - 0.5) * 0.36, v + 0.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=12.5, fontweight="bold" if win == 5 else "normal")
ax.set_xticks(x, ["Calendar known\n4 weeks ahead", "8 weeks ahead", "12 weeks ahead"], fontsize=12.5)
ax.set_ylim(0, 31)
viz.quiet_value_axis(ax)
ax.tick_params(length=0, pad=6)
ax.legend(loc="upper left", frameon=False, fontsize=11.5)
viz.source(fig, "Source: 650 item replay with real demand and the Phase 4 retrained forecasts. An upper bound, because promotions are assumed to run exactly as agreed.")
viz.save(fig, "p5_12_calendar_saves_stock")
