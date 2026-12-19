# %% [markdown]
# # How the pieces connect
#
# One picture of the whole project so far. Each lane is a phase. The boxes on the left
# are what the phase reads, and the dark blue box on the right is what it makes. A grey
# box is a raw file. A light blue box is a table this project made in an earlier phase.
#
# Run it with `python -m walkthroughs.05_how_it_connects`. It writes
# `reports/figures/guide_01_how_it_connects.png`.

# %%
import textwrap

from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from src import viz

RAW_FILL, RAW_EDGE = "#ecebe5", "#b9b8b0"
MADE_FILL, MADE_EDGE = "#dbe9fb", viz.BLUE
OUT_FILL = viz.BLUE

TITLE = "Seven files become one forecast in three steps"
SUBTITLE = "Grey boxes are raw files. Light blue boxes are tables this project made. Dark blue is what each step produces."

lanes = [
    ("1  Prepare the sales history", [
        ("Daily sales", "125 million lines", "raw"),
    ], ("Weekly demand table", "One row per store, item and week. 27 million rows.")),
    ("2  Sort the range into segments", [
        ("Weekly demand table", "from step 1", "made"),
        ("Items", "category, perishable", "raw"),
        ("Daily promotion flags", "from daily sales", "raw"),
    ], ("Labels for every item and series", "Importance, steadiness, season, who owns it.")),
    ("3  Forecast, and test the forecast", [
        ("Weekly demand table", "from step 1", "made"),
        ("Labels", "from step 2", "made"),
        ("Stores", "city, state, type", "raw"),
        ("Items", "category, class", "raw"),
        ("Holidays", "national and local", "raw"),
        ("Promotion plan", "next 16 days", "raw"),
    ], ("Forecast with a range", "12 weeks, for 148,677 series.")),
]

width, height = 14.0, 7.8
fig = viz.new_fig(width, height)
viz.title_block(fig, TITLE, SUBTITLE, wrap=78, sub_wrap=130)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, width)
ax.set_ylim(0, height)
ax.axis("off")


def chip(x, y, w, h, title, sub, kind):
    fill, edge, ink = {"raw": (RAW_FILL, RAW_EDGE, viz.INK), "made": (MADE_FILL, MADE_EDGE, viz.INK),
                       "out": (OUT_FILL, OUT_FILL, "white")}[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06", facecolor=fill,
                                edgecolor=edge, linewidth=1.4))
    title_text = textwrap.fill(title, int(w * 9.6))
    sub_text = textwrap.fill(sub, int(w * 10.5))
    n_title = title_text.count("\n") + 1
    ax.text(x + w / 2, y + h - 0.12, title_text, ha="center", va="top", fontsize=11.5, fontweight="bold", color=ink, linespacing=1.15)
    ax.text(x + w / 2, y + h - 0.12 - 0.22 * n_title - 0.06, sub_text, ha="center", va="top", fontsize=9.5,
            color=ink if kind == "out" else viz.INK_SOFT, linespacing=1.2)


top_in = height - viz.title_height(TITLE, SUBTITLE, 78, 130) - 0.05
lane_h = 1.62
chip_h = 1.08
in_w, gap, out_w = 1.55, 0.10, 2.75
for i, (label, inputs, (out_title, out_sub)) in enumerate(lanes):
    y_label = top_in - i * lane_h
    ax.text(0.35, y_label, label, fontsize=13, fontweight="bold", color=viz.INK, va="top")
    y = y_label - 0.34 - chip_h
    x = 0.35
    for title, sub, kind in inputs:
        chip(x, y, in_w, chip_h, title, sub, kind)
        x += in_w + gap
    ox = width - 0.35 - out_w
    ax.add_patch(FancyArrowPatch((x + 0.02, y + chip_h / 2), (ox - 0.06, y + chip_h / 2), arrowstyle="-|>",
                                 mutation_scale=18, color=viz.INK_SOFT, linewidth=1.6))
    chip(ox, y, out_w, chip_h, out_title, out_sub, "out")

y_note = top_in - 3 * lane_h
ax.text(0.35, y_note, "Not read by the models", fontsize=12, fontweight="bold", color=viz.INK_SOFT, va="top")
chip(0.35, y_note - 0.34 - 0.80, 3.4, 0.80, "Oil price", "never used as an input", "raw")
chip(3.9, y_note - 0.34 - 0.80, 3.4, 0.80, "Customer transactions", "used once, to confirm closed stores", "raw")
viz.source(fig, "Source: the code in src/. The sample submission file in the download was not used.")
viz.save(fig, "guide_01_how_it_connects")
