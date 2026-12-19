# %% [markdown]
# # Which methods were tried, and how accurate is each one?
#
# Every method in the Phase 3 backtest, scored on the same 2.3 million weeks of the
# past. Two measures carry the results.
#
# * **Error (WAPE).** The total miss in units as a share of the units sold.
# * **Accuracy.** 100% minus the error. An error of 33% is an accuracy of 67%.
#
# Run `python -m src.metric_check` first if `outputs/profile/method_scoreboard.csv`
# does not exist yet.

# %%
import numpy as np
import pandas as pd

from src import config, metric_check, viz

PROFILE = config.OUTPUTS / "profile"
if not (PROFILE / "method_scoreboard.csv").exists():
    metric_check.main()


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(PROFILE / f"{name}.csv", keep_default_na=False, na_values=[""])


CHAMPION, BENCHMARK = "lgbm_promotion", "ma13_calendar"

# %% [markdown]
# ## 1. The scoreboard
#
# Eighteen methods in three groups. The simple rules need no model at all. The
# statistical methods fit a small model to each shelf. The machine learning versions
# learn from every shelf at once.

# %%
sb = load("method_scoreboard")
sb[["group", "name", "store_wape", "store_accuracy", "item_wape", "item_accuracy", "store_bias"]].round(3)

# %%
best = sb.set_index("method")
gap = (best.loc[CHAMPION, "store_accuracy"] - best.loc[BENCHMARK, "store_accuracy"]) * 100
shown = sb.sort_values("store_accuracy", ascending=True).reset_index(drop=True)

fig = viz.new_fig(11.5, 7.6)
top = viz.title_block(
    fig,
    f"Machine learning beats the best simple method by {gap:.1f} points",
    "Forecast accuracy for one item in one store over 12 weeks, on the same 2.3 million test weeks. Accuracy is 100% minus the error.",
    wrap=66, sub_wrap=112,
)
ax = fig.add_axes([0.41, 0.09, 0.52, top - 0.09])
colours = [viz.BLUE if m == CHAMPION else viz.ORANGE if m == BENCHMARK else viz.CONTEXT for m in shown.method]
ax.hlines(range(len(shown)), 0.50, shown.store_accuracy, color=viz.GRID, lw=1.6, zorder=1)
ax.scatter(shown.store_accuracy, range(len(shown)), s=110, color=colours, zorder=3, edgecolor=viz.SURFACE, linewidth=2)
for i, r in shown.iterrows():
    tag = "  champion" if r.method == CHAMPION else "  benchmark to beat" if r.method == BENCHMARK else ""
    ax.text(r.store_accuracy + 0.006, i, f"{r.store_accuracy:.1%}", va="center", fontsize=11.5, fontweight="bold")
    ax.text(0.712, i, f"error {r.store_wape:.1%}{tag}", va="center", fontsize=10, color=viz.INK_SOFT)
ax.set_yticks(range(len(shown)), shown.name, fontsize=11)
ax.set_xlim(0.50, 0.80)
ax.set_xticks([0.50, 0.55, 0.60, 0.65, 0.70], ["50%", "55%", "60%", "65%", "70%"])
ax.set_ylim(-0.7, len(shown) - 0.3)
ax.grid(axis="x", visible=True)
ax.tick_params(length=0)
viz.source(fig, "Source: rolling backtest at eight past dates, 25,426 shelves. The axis starts at 50%.")
viz.save(fig, "p3_12_method_accuracy")

# %% [markdown]
# ## 2. The same table, with both planning levels
#
# One item in one store is the level at which stock is divided between stores. One item
# across the account adds the stores up, which is the level a manufacturer plans at. The
# stores average each other out, so every method is between 12 and 19 points more accurate there.

# %%
def lean(b: float) -> str:
    return "level" if abs(b) < 0.005 else f"{abs(b):.0%} {'low' if b < 0 else 'high'}"


rows = [[r["name"], r.what_it_does, f"{r.store_wape:.1%}", f"{r.store_accuracy:.1%}", f"{r.item_wape:.1%}",
         f"{r.item_accuracy:.1%}", lean(r.store_bias)] for _, r in sb.iterrows()]
fig = viz.table_figure(
    "All 18 methods, scored on the same 2.3 million weeks",
    "Error is WAPE and accuracy is 100% minus error. Across the account adds up the stores of each item before scoring.",
    ["Method", "What it does", "One store: error", "One store: accuracy", "Across the account: error",
     "Across the account: accuracy", "Lean at store level"],
    rows, widths=[3.0, 3.6, 0.95, 1.05, 1.2, 1.25, 1.05], font=10.2, emphasis_col=3,
    source_text="Source: rolling backtest at eight past dates. Lean is the average direction of the miss, and 5% or more in one direction rules a method out as champion.",
)
viz.save(fig, "p3_13_method_table")

# %% [markdown]
# ## 3. The two slow methods
#
# ARIMA takes 430 seconds per 1,000 shelves, which is days of computing for the full
# test. Seasonal Holt Winters needs two full years of history and produced a forecast for
# only half of the weeks. Both were scored on a slice of 300 shelves at the last two test
# dates, next to the other methods on the same weeks.

# %%
slow = load("slow_methods_slice")
slow.round(3)

# %%
seconds_text = {"ma13_calendar": "under 1 s", "lgbm_promotion": "about 1 s", "ses": "0.4 s", "croston": "0.2 s", "tsb": "0.2 s",
                "theta": "37 s", "ets": "11 s", "arima": "430 s", "holt_winters": "38 s"}
main_slice = slow[slow.slice.str.startswith("300")].sort_values("wape")
hw_rows = slow[slow.slice.str.startswith("Weeks")].set_index("method")
rows = [[r["name"], f"{r.wape:.1%}", f"{r.accuracy:.1%}", lean(r.bias), seconds_text[r.method]] for _, r in main_slice.iterrows()]
hw = hw_rows.loc["holt_winters"]
rows.append(["Seasonal Holt Winters, only the weeks where it ran", f"{hw.wape:.1%}", f"{hw.accuracy:.1%}", lean(hw.bias), seconds_text["holt_winters"]])
arima = main_slice.set_index("method").loc["arima"]
avg = main_slice.set_index("method").loc["ma13_calendar"]
fig = viz.table_figure(
    f"ARIMA ties a simple average at {arima.seconds_per_1000_series:,.0f} seconds per 1,000 shelves",
    "Scored on 300 shelves at the last two test dates, because these methods are too slow for the full test.",
    ["Method", "Error", "Accuracy", "Lean", "Computer time per 1,000 shelves"],
    rows, widths=[4.3, 1.0, 1.1, 1.1, 2.4], font=11, emphasis_col=2,
    source_text=(f"Holt Winters produced a forecast for {hw.share_of_slice_weeks_with_a_forecast:.0%} of the weeks. "
                 f"On those weeks the 13 week average with calendar adjustment scored {hw_rows.loc['ma13_calendar', 'wape']:.1%} error."),
)
viz.save(fig, "p3_14_slow_methods")
