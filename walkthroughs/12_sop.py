# %% [markdown]
# # Phase 6: what should leadership approve this cycle?
#
# An S&OP meeting reconciles the demand plan with what supply can do, then decides. This phase does the second half
# with numbers from Phases 3 to 5. The data holds no capacity, so supply is shown as a requirement against the run rate
# of the last 12 weeks of sales, and the business supplies the real ceiling. No prices exist either, so every trade off
# is in units, weeks of supply and points of demand.
#
# Run these first if `outputs/sop` is empty:
#
#     python -m src.inventory_sim
#     python -m src.sop_options

# %%
import numpy as np
import pandas as pd
import textwrap

from matplotlib.patches import FancyBboxPatch

from src import config, viz

SOP = config.OUTPUTS / "sop"
INV = config.OUTPUTS / "inventory"
weeks = pd.read_csv(SOP / "supply_requirement_by_week.csv")
family = pd.read_csv(SOP / "supply_requirement_by_family.csv")
asks = pd.read_csv(SOP / "ask_summary.csv")
options = pd.read_csv(SOP / "option_runs.csv")
equiv = pd.read_csv(SOP / "supplier_delivery_stock_equivalent.csv").iloc[0]
calendar = pd.read_csv(SOP / "calendar_lock_saving.csv")
coverage = pd.read_csv(SOP / "planner_and_stockout_coverage.csv")
visibility = pd.read_csv(config.OUTPUTS / "promo" / "plan_visibility.csv")
RUN_RATE = float(weeks.run_rate_units.iloc[0])
a = asks.set_index("option")


def m(x: float) -> str:
    return f"{x / 1e6:,.1f}M"


# %% [markdown]
# ## 1. Demand review: where does the plan sit against recent sales?
#
# The plan is the Phase 3 champion forecast for the next 12 weeks. The reference is what the same shelves sold per week
# over the last 12 weeks. A plan far from recent sales needs a reason before supply is asked to follow it.

# %%
total_gap = 100 * (weeks.forecast_units.sum() / (12 * RUN_RATE) - 1)
above = weeks[weeks.forecast_vs_run_rate_pct > 0]
weeks[["week", "week_start", "forecast_units", "run_rate_units", "forecast_vs_run_rate_pct"]].round(1)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"The demand plan sits {abs(total_gap):.0f}% under recent sales, peaking in weeks {' and '.join(str(w) for w in above.week)}",
    "Forecast units a week for the next 12 weeks, against the weekly average of the last 12 weeks of sales on the same shelves.",
)
ax = fig.add_axes([0.10, 0.12, 0.84, top - 0.12])
ax.plot(weeks.week, weeks.forecast_units / 1e6, color=viz.BLUE, lw=3.2, marker="o", ms=7)
ax.axhline(RUN_RATE / 1e6, color=viz.INK_SOFT, lw=1.8, ls="--")
ax.text(12.35, RUN_RATE / 1e6 - 0.04, f"Last 12 weeks\n{RUN_RATE / 1e6:.2f}M a week", va="top", fontsize=11.5, color=viz.INK_SOFT)
for _, r in above.iterrows():
    ax.text(r.week, r.forecast_units / 1e6 + 0.07, f"+{r.forecast_vs_run_rate_pct:.1f}%", ha="center", fontsize=12, fontweight="bold", color=viz.BLUE)
low = weeks.loc[weeks.forecast_vs_run_rate_pct.idxmin()]
ax.text(low.week, low.forecast_units / 1e6 - 0.11, f"{low.forecast_vs_run_rate_pct:.1f}%", ha="center", va="top", fontsize=12, color=viz.INK_SOFT)
ax.set_xlim(0.6, 14.0)
ax.set_ylim(5.0, 6.5)
ax.set_xticks(range(1, 13), [f"{i}" if i > 1 else "Week 1" for i in range(1, 13)], fontsize=10.5)
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}M")
viz.light_grid(ax)
viz.source(fig, "Source: Phase 3 champion forecast for the 12 weeks from 14 August 2017, and sales of the same shelves. Units.")
viz.save(fig, "p6_01_plan_against_recent_sales")

# %% [markdown]
# ## 2. Which categories sit furthest from recent sales?
#
# The same comparison by category. Weeks that hold a month start run higher, so the 12 week figure is the fair read.

# %%
big = family[family.run_rate_units_per_week >= 0.01 * RUN_RATE].copy().sort_values("forecast_vs_run_rate_pct")
big[["family", "run_rate_units_per_week", "forecast_12_weeks", "forecast_vs_run_rate_pct"]].round(1)

# %%
fig = viz.new_fig(9.5, 5.6)
gap_two = big.nsmallest(2, "forecast_vs_run_rate_pct")
top = viz.title_block(
    fig,
    f"{gap_two.family.iloc[0]} and {gap_two.family.iloc[1].lower()} sit furthest under recent sales",
    "Twelve week forecast against the last 12 weeks of sales, by category. Categories that hold at least 1% of units.",
)
ax = fig.add_axes([0.24, 0.07, 0.68, top - 0.07])
big = big.sort_values("forecast_vs_run_rate_pct", ascending=False).reset_index(drop=True)
for i, r in big.iterrows():
    hot = r.family in set(gap_two.family)
    ax.barh(i, r.forecast_vs_run_rate_pct, color=viz.BLUE if hot else viz.CONTEXT, height=0.62)
    ax.text(r.forecast_vs_run_rate_pct - 0.25, i, f"{r.forecast_vs_run_rate_pct:.1f}%", va="center", ha="right", fontsize=11.5,
            fontweight="bold" if hot else "normal")
ax.set_yticks(range(len(big)), big.family, fontsize=11.5)
ax.set_ylim(len(big) - 0.5, -0.5)
ax.set_xlim(big.forecast_vs_run_rate_pct.min() * 1.25, 0.5)
ax.set_xticks([])
ax.axvline(0, color=viz.AXIS, lw=1.2)
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 3 champion forecast and sales of the same shelves, last 12 weeks. Units.")
viz.save(fig, "p6_02_plan_against_recent_sales_by_category")

# %% [markdown]
# ## 3. Supply review: what does each ask need from supply?
#
# Every option below was run on the same 500 simulated futures of Phase 5, with no cap on supply. The extra units each
# option orders over 12 weeks, compared with the 95% base case, are divided by the weekly run rate, which turns units
# into weeks of current supply.

# %%
rows = [("99% service for every item", "99% for every item"), ("98% service for every item", "98% for every item"),
        ("Lead times 2 weeks longer, planned for", "Lead times 2 weeks longer, planned for"),
        ("Lead times 1 week longer, planned for", "Lead times 1 week longer, planned for"),
        ("Demand up 20%, noticed after 1 week", "Demand 20% higher, noticed after 1 week"),
        ("Halve late deliveries", "Late deliveries halved")]
need = pd.DataFrame([{"label": lab, "weeks_of_supply": a.loc[key, "extra_orders_12_weeks"] / RUN_RATE,
                      "units": a.loc[key, "extra_orders_12_weeks"]} for lab, key in rows]).sort_values("weeks_of_supply", ascending=False)
need.round(2)

# %%
fig = viz.new_fig(9.5, 5.4)
n99 = need[need.label.str.startswith("99")].iloc[0]
top = viz.title_block(
    fig,
    f"A 99% target asks supply for {n99.weeks_of_supply:.1f} extra weeks of volume",
    "Extra units ordered over the next 12 weeks against the 95% base case, in weeks of current supply. Supply is not capped.",
)
ax = fig.add_axes([0.40, 0.07, 0.50, top - 0.07])
need = need.reset_index(drop=True)
for i, r in need.iterrows():
    hot = r.label.startswith("99")
    ax.barh(i, r.weeks_of_supply, color=viz.BLUE if hot else viz.CONTEXT, height=0.62)
    ax.text(r.weeks_of_supply + 0.05, i, f"{r.weeks_of_supply:.1f} weeks ({m(r.units)} units)", va="center", fontsize=11.5,
            fontweight="bold" if hot else "normal")
ax.set_yticks(range(len(need)), need.label, fontsize=11.5)
ax.set_ylim(len(need) - 0.5, -0.5)
ax.set_xlim(0, need.weeks_of_supply.max() * 1.9)
ax.set_xticks([])
for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, f"Source: Phase 5 simulation, 500 futures. A week of supply is {RUN_RATE / 1e6:.2f}M units. Lead times, late deliveries and starting stock are simulated (sim_).")
viz.save(fig, "p6_03_what_each_ask_needs_from_supply")

# %% [markdown]
# ## 4. Ask 1: the service target

# %%
sweep = options[options.ask == "Service target"].copy()
sweep["target"] = [0.90, 0.95, 0.97, 0.98, 0.99, 0.995]
sweep["stock_weeks"] = sweep.safety_stock_units / RUN_RATE
sweep[["target", "lost_units_pct_of_demand", "safety_stock_units", "stock_weeks"]].round(2)

# %%
s95 = sweep[sweep.target == 0.95].iloc[0]
s99 = sweep[sweep.target == 0.99].iloc[0]
fig = viz.new_fig(9.5, 5.6)
top = viz.title_block(
    fig,
    f"99% doubles the stock to win back {s95.lost_units_pct_of_demand - s99.lost_units_pct_of_demand:.0f} points of sales",
    "Share of 12 week demand lost against safety stock, with simulated late deliveries in place. Each dot is a target for every item.",
)
ax = fig.add_axes([0.10, 0.13, 0.80, top - 0.13])
ax.plot(sweep.safety_stock_units / 1e6, sweep.lost_units_pct_of_demand, color=viz.CONTEXT, lw=3, zorder=1)
place = {0.90: (0.25, 0.4, "left", "bottom"), 0.95: (0.2, 0.6, "left", "bottom"), 0.97: (0.0, 0, "left", "bottom"),
         0.98: (0.25, 0.5, "left", "bottom"), 0.99: (0.25, 0.5, "left", "bottom"), 0.995: (-0.25, 0.7, "right", "bottom")}
for _, r in sweep.iterrows():
    chosen = r.target == 0.95
    ax.scatter([r.safety_stock_units / 1e6], [r.lost_units_pct_of_demand], s=190 if chosen else 110, color=viz.BLUE if chosen else viz.INK_SOFT,
               zorder=3, edgecolor=viz.SURFACE, linewidth=2)
    if r.target in (0.97, 0.995):
        ax.text(r.safety_stock_units / 1e6, r.lost_units_pct_of_demand + 0.55, f"{r.target:.1%}".replace(".0%", "%"), ha="center", fontsize=10.5, color=viz.MUTED)
    if r.target in (0.90, 0.95, 0.98, 0.99):
        dx, dy, ha, va = place[r.target]
        ax.text(r.safety_stock_units / 1e6 + dx, r.lost_units_pct_of_demand + dy, f"{r.target:.0%}: {r.safety_stock_units / 1e6:.1f}M units\n{r.lost_units_pct_of_demand:.1f}% lost",
                ha=ha, va=va, fontsize=11.5, color=viz.BLUE if chosen else viz.INK_SOFT, fontweight="bold" if chosen else "normal")
ax.set_xlim(2.5, 19)
ax.set_ylim(0, 12.5)
ax.set_xticks([4, 8, 12, 16], ["4M", "8M", "12M", "16M"])
ax.set_xlabel("Safety stock, units", fontsize=11.5, color=viz.INK_SOFT)
ax.set_yticks([0, 4, 8, 12], ["0%", "4%", "8%", "12%"])
viz.light_grid(ax)
viz.source(fig, "Source: Phase 5 simulation of 3,859 items, 500 futures. Lead times, late deliveries and starting stock are simulated (sim_).")
viz.save(fig, "p6_04_service_target_trade_off")

# %% [markdown]
# ## 5. Ask 2: delivery reliability and lead times

# %%
late = options[options.ask == "Supplier delivery"].set_index("option")
late[["lost_units_pct_of_demand", "safety_stock_units", "units_ordered_12_weeks"]].round(2)

# %%
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    f"Halving late deliveries equals {equiv.extra_safety_stock_units / 1e6:.0f} million units of stock",
    "Share of 12 week demand lost with late deliveries as simulated, halved and removed. Stock levels are the same in all three.",
)
ax = fig.add_axes([0.08, 0.14, 0.86, top - 0.14])
order = [("Late deliveries as simulated", "As simulated"), ("Late deliveries halved", "Halved"), ("No late deliveries", "None")]
for i, (key, lab) in enumerate(order):
    v = late.loc[key, "lost_units_pct_of_demand"]
    ax.bar(i, v, width=0.55, color=viz.BLUE if key == "Late deliveries halved" else viz.CONTEXT)
    ax.text(i, v + 0.2, f"{v:.1f}%", ha="center", fontsize=14, fontweight="bold")
ax.text(1, late.loc["Late deliveries halved", "lost_units_pct_of_demand"] / 2,
        f"Stock needed for\nthe same result:\n+{equiv.extra_safety_stock_units / 1e6:.1f}M units\n({100 * equiv.extra_safety_stock_units / late.loc['Late deliveries as simulated', 'safety_stock_units']:.0f}% more)",
        ha="center", va="center", fontsize=12, color=viz.SURFACE, fontweight="bold")
ax.set_xticks(range(3), [lab for _, lab in order], fontsize=12.5)
ax.set_xlim(-0.6, 2.6)
ax.set_ylim(0, 9)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 5 simulation, same 500 futures. Delivery performance is simulated (sim_) and replaced by real records.")
viz.save(fig, "p6_05_delivery_reliability_in_stock")

# %% [markdown]
# ## 6. Ask 3: how far ahead to lock the promotion calendar

# %%
vis = visibility[visibility.reading == "Weeks 3 to 12, promoted"].set_index("plan_known_weeks")
calendar[["calendar_locked_weeks_ahead", "saved_units", "saved_pct_of_safety_stock"]].round(1)

# %%
fig = viz.new_fig(10.5, 5.6)
top = viz.title_block(
    fig,
    "A 4 week calendar lock frees the stock, 8 to 12 weeks fix the lean",
    "Both panels assume promotions run as agreed, so they are upper bounds. Lock is how many weeks ahead the calendar is agreed.",
    wrap=62, sub_wrap=100,
)
left = fig.add_axes([0.07, 0.12, 0.38, top - 0.16])
right = fig.add_axes([0.57, 0.12, 0.38, top - 0.16])
lock = calendar.calendar_locked_weeks_ahead.tolist()
for i, r in calendar.iterrows():
    left.bar(i, r.saved_units / 1e6, width=0.55, color=viz.BLUE if r.calendar_locked_weeks_ahead == 4 else viz.CONTEXT)
    left.text(i, r.saved_units / 1e6 + 0.012, f"{r.saved_units / 1e6:.2f}M", ha="center", fontsize=12.5, fontweight="bold")
left.set_xticks(range(3), [f"{w} weeks" for w in lock], fontsize=12)
left.set_ylim(0, calendar.saved_units.max() / 1e6 * 1.3)
left.set_yticks([])
left.set_title("Safety stock saved, units", loc="left", fontsize=12.5, color=viz.INK_SOFT, fontweight="bold")
for i, w in enumerate(lock):
    v = -vis.loc[w, "bias_pct"]
    right.bar(i, v, width=0.55, color=viz.BLUE if w == 8 else viz.CONTEXT)
    right.text(i, v + 0.4, f"{v:.0f}% low", ha="center", fontsize=12.5, fontweight="bold")
right.set_xticks(range(3), [f"{w} weeks" for w in lock], fontsize=12)
right.set_ylim(0, 21)
right.set_yticks([])
right.set_title(f"Lean on promoted weeks 3 to 12 (today {-vis.loc[2, 'bias_pct']:.0f}% low)", loc="left", fontsize=12.5, color=viz.INK_SOFT, fontweight="bold")
for ax_ in (left, right):
    for side in ("top", "right", "left"):
        ax_.spines[side].set_visible(False)
    ax_.tick_params(length=0)
viz.source(fig, "Source: Phase 4 retrained forecasts and Phase 5 replay on 650 items, applied to the simulated stock of each lead time group.")
viz.save(fig, "p6_06_calendar_lock")

# %% [markdown]
# ## 7. Ask 4: where planner time goes

# %%
coverage.round(1)

# %%
cov = coverage.set_index("list")
sel = [("Planner queue (top 100)", "Queue only\n100 items"), ("Stockout list (top 50)", "Stockout list only\n50 items"),
       ("Queue plus stockout list (top 50)", "Queue plus top 50\nstockout items\n130 items"), ("Queue plus stockout list (top 100)", "Queue plus top 100\nstockout items\n171 items")]
fig = viz.new_fig(9.5, 5.6)
q = cov.loc["Planner queue (top 100)", "share_of_expected_lost_units_pct"]
both = cov.loc["Queue plus stockout list (top 50)", "share_of_expected_lost_units_pct"]
top = viz.title_block(
    fig,
    f"Adding 50 stockout items lifts coverage of lost sales from {q:.0f}% to {both:.0f}%",
    "Share of the 12 week expected lost units that sit on the list a planner reviews. The two lists overlap on 20 of the top 50 items.",
)
ax = fig.add_axes([0.08, 0.17, 0.86, top - 0.17])
for i, (key, lab) in enumerate(sel):
    v = cov.loc[key, "share_of_expected_lost_units_pct"]
    ax.bar(i, v, width=0.55, color=viz.BLUE if "top 50\nstockout" in lab else viz.CONTEXT)
    ax.text(i, v + 0.6, f"{v:.0f}%", ha="center", fontsize=14, fontweight="bold")
ax.set_xticks(range(len(sel)), [lab for _, lab in sel], fontsize=11)
ax.set_ylim(0, 32)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 4 planner queue (next 2 weeks) and Phase 5 stockout risk list (12 weeks). Lost units are simulated.")
viz.save(fig, "p6_07_planner_time")

# %% [markdown]
# ## 8. Ask 5: how fast to react when demand runs high

# %%
react = options[options.ask == "Reaction speed"].copy()
labels = {"Demand 20% higher, noticed after 1 week": "1 week", "Demand 20% higher, noticed after 2 weeks": "2 weeks",
          "Demand 20% higher, noticed after 4 weeks": "4 weeks", "Demand 20% higher, noticed after 8 weeks": "8 weeks",
          "Demand 20% higher, not noticed": "Never"}
react["label"] = react.option.map(labels)
react[["label", "lost_units_pct_of_demand", "units_ordered_12_weeks"]].round(2)

# %%
base_lost = float(options.loc[options.option == "Late deliveries as simulated", "lost_units_pct_of_demand"].iloc[0])
per_week = (react.set_index("label").loc["8 weeks", "lost_units_pct_of_demand"] - react.set_index("label").loc["1 week", "lost_units_pct_of_demand"]) / 7
print(f"points of demand per week of delay: {per_week:.2f}")
fig = viz.new_fig(9.5, 5.4)
top = viz.title_block(
    fig,
    "Each week of delay costs half a point of sales",
    "Share of 12 week demand lost when demand runs 20% above forecast, by how many weeks pass before planners notice and raise the forecast.",
)
ax = fig.add_axes([0.08, 0.15, 0.86, top - 0.15])
for i, r in react.reset_index(drop=True).iterrows():
    ax.bar(i, r.lost_units_pct_of_demand, width=0.55, color=viz.BLUE if r.label == "1 week" else viz.CONTEXT)
    ax.text(i, r.lost_units_pct_of_demand + 0.25, f"{r.lost_units_pct_of_demand:.1f}%", ha="center", fontsize=14, fontweight="bold")
ax.axhline(base_lost, color=viz.INK_SOFT, lw=1.6, ls="--")
ax.text(4.38, base_lost + 0.2, f"Base case {base_lost:.1f}%", ha="left", va="bottom", fontsize=11.5, color=viz.INK_SOFT)
ax.set_xticks(range(len(react)), react.label, fontsize=12.5)
ax.set_xlabel("Weeks before the forecast is raised", fontsize=11.5, color=viz.INK_SOFT)
ax.set_ylim(0, 16)
ax.set_xlim(-0.6, 5.6)
ax.set_yticks([])
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
viz.source(fig, "Source: Phase 5 simulation, same 500 futures. Late deliveries and lead times are simulated (sim_).")
viz.save(fig, "p6_08_reaction_speed")

# %% [markdown]
# ## 9. The S&OP cycle these decisions sit in

# %%
fig = viz.new_fig(10.5, 5.2)
top = viz.title_block(fig, "One monthly cycle, with a weekly check between meetings",
                      "What each step looks at and which part of this project feeds it.", wrap=64)
ax = fig.add_axes([0.0, 0.07, 1.0, top - 0.07])
ax.set_xlim(0, 10.5)
ax.set_ylim(0, 4.2)
ax.axis("off")
steps = [("1  Product review", "Week 1", "New and retiring items, range changes", "Phase 2 treatments"),
         ("2  Demand review", "Week 2", "Forecast and range, promotion calendar, planner queue and override log", "Phases 3 and 4"),
         ("3  Supply review", "Week 3", "Supply needed against recent run rate, delivery reliability, lead times", "Phase 5 and this phase"),
         ("4  Pre S&OP", "Week 3", "Close gaps, size each option in units, draft the recommendation", "This phase"),
         ("5  Executive S&OP", "Week 4", "Decide, name owners, record the decision", "The decision memo")]
w, gap = 1.85, 0.18
for i, (head, when, body, feed) in enumerate(steps):
    x = 0.25 + i * (w + gap)
    ax.add_patch(FancyBboxPatch((x, 1.55), w, 2.3, boxstyle="round,pad=0.02,rounding_size=0.06", facecolor="#f1f0eb", edgecolor=viz.BLUE if i == 4 else viz.AXIS, lw=2 if i == 4 else 1))
    ax.text(x + 0.12, 3.72, head, fontsize=12, fontweight="bold", va="top", color=viz.INK)
    ax.text(x + 0.12, 3.38, when, fontsize=10.5, va="top", color=viz.BLUE, fontweight="bold")
    ax.text(x + 0.12, 3.05, textwrap.fill(body, 21), fontsize=10.5, va="top", color=viz.INK_SOFT, linespacing=1.25)
    ax.text(x + 0.12, 1.68, textwrap.fill(feed, 21), fontsize=10, va="bottom", color=viz.MUTED, style="italic")
ax.add_patch(FancyBboxPatch((0.25, 0.25), 9.95, 0.95, boxstyle="round,pad=0.02,rounding_size=0.06", facecolor="none", edgecolor=viz.BLUE, lw=1.6, ls="--"))
ax.text(0.45, 1.05, "Every week", fontsize=12, fontweight="bold", va="top", color=viz.BLUE)
ax.text(0.45, 0.72, "Planner queue and stockout list, forecast lean, demand running 20% over, any lead time change goes to the order policy at once",
        fontsize=10.5, va="top", color=viz.INK_SOFT)
viz.source(fig, "Source: project design. Timings are a proposed setting for a monthly cycle.")
viz.save(fig, "p6_09_sop_cycle")

# %% [markdown]
# ## 10. The memo on one page

# %%
r_ = react.set_index("label")
per_week_units = (r_.loc["8 weeks", "lost_units"] - r_.loc["1 week", "lost_units"]) / 7
fig = viz.table_figure(
    "Five asks for leadership, one recommendation each",
    "Figures come from the Phase 4 and 5 simulations, in units. Prices are not in the data, so none are assumed.",
    ["Ask", "Recommendation", "What it means", "Owner"],
    [["1. Service target", "Keep 95% for every item",
      f"99% holds {s99.safety_stock_units / s95.safety_stock_units:.1f} times the stock to win back {s95.lost_units_pct_of_demand - s99.lost_units_pct_of_demand:.1f} points of sales",
      "Demand planning lead"],
     ["2. Delivery and lead times", "Share delivery records, aim to halve late deliveries, pass every lead time change to orders at once",
      f"Halving is worth {equiv.extra_safety_stock_units / 1e6:.1f}M units of stock. One week longer, unplanned, loses {a.loc['Lead times 1 week longer, not planned for', 'lost_units_pct_of_demand']:.0f}% against {a.loc['Lead times 1 week longer, planned for', 'lost_units_pct_of_demand']:.0f}% planned",
      "Supply planning and logistics"],
     ["3. Promotion calendar", "Lock 8 weeks ahead for promoted items, 4 weeks at the least",
      f"Frees {calendar.loc[calendar.calendar_locked_weeks_ahead == 8, 'saved_units'].iloc[0] / 1e6:.1f}M units of stock and cuts the low lean on promoted weeks from {-vis.loc[2, 'bias_pct']:.0f}% to {-vis.loc[8, 'bias_pct']:.0f}%",
      "Sales and key account"],
     ["4. Planner time", "Review the 100 item queue plus the top 50 stockout items, log every override, no blanket multipliers",
      f"Covers {both:.0f}% of expected lost sales against {q:.0f}% for the queue alone", "Demand planning lead"],
     ["5. Reaction speed", "Weekly exception review, act within 1 to 2 weeks when demand runs 20% over",
      f"Each week of delay costs half a point of sales, about {per_week_units / 1e6:.1f}M units",
      "Demand and supply planning"]],
    [1.75, 2.9, 3.1, 1.6], font=10.5, source_text="Source: Phases 3 to 6 of this project. Lead times, late deliveries and starting stock are simulated (sim_).", emphasis_col=1)
viz.save(fig, "p6_10_five_asks")
