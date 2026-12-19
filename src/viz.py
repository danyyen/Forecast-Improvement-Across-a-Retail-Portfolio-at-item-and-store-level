"""One look for every chart in the project.

The rules are the ones a planning director would ask for in a review.

* One chart, one message. The headline states the finding in plain words.
* One accent colour carries the point and everything else is grey.
* Labels sit on the data. Axes and gridlines appear only when a reader needs them.
* Big type, few words. Technical detail belongs in the report, not on the chart.
* Nothing needs a second axis.

The colours come from a palette that was checked for colour blind safety.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from src import config

# Surfaces and ink
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SOFT = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
CONTEXT = "#b9b8b0"      # the grey for everything that is not the point

# Accent colours, used in this order
BLUE = "#2a78d6"
ORANGE = "#eb6834"

FONT = ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"]


def setup() -> None:
    matplotlib.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "font.family": "sans-serif",
        "font.sans-serif": FONT,
        "text.color": INK,
        "axes.edgecolor": AXIS,
        "axes.labelcolor": INK_SOFT,
        "axes.linewidth": 1.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.grid": False,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": INK_SOFT,
        "ytick.color": INK_SOFT,
        "xtick.labelsize": 12,
        "ytick.labelsize": 12,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "lines.solid_capstyle": "round",
        "figure.dpi": 110,
        "savefig.dpi": 200,
    })


def new_fig(width: float = 9.5, height: float = 5.4):
    setup()
    return plt.figure(figsize=(width, height))


def title_block(fig, title: str, subtitle: str = "", wrap: int = 56, sub_wrap: int = 92) -> float:
    """Put the finding at the top and one line of context under it.

    Returns the figure fraction where the plotting area should end at the top.
    """
    h = fig.get_figheight()
    title_text = textwrap.fill(title, wrap)
    n_title = title_text.count("\n") + 1
    y = 1 - 0.30 / h
    fig.text(0.02, y, title_text, ha="left", va="top", fontsize=20, fontweight="bold",
             color=INK, linespacing=1.2)
    y -= (n_title * 0.36 + 0.14) / h
    if subtitle:
        sub_text = textwrap.fill(subtitle, sub_wrap)
        n_sub = sub_text.count("\n") + 1
        fig.text(0.02, y, sub_text, ha="left", va="top", fontsize=12.5, color=INK_SOFT, linespacing=1.3)
        y -= (n_sub * 0.22 + 0.22) / h
    return y


def source(fig, text: str) -> None:
    """A short source line. Method detail goes in the report."""
    fig.text(0.02, 0.018, text, ha="left", va="bottom", fontsize=9.5, color=MUTED)


def quiet_value_axis(ax) -> None:
    """Hide the value axis. Use when the bars or points carry their own labels."""
    ax.get_yaxis().set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.grid(False)


def light_grid(ax) -> None:
    """A few faint horizontal lines so a reader can judge height."""
    ax.grid(axis="y", visible=True)
    ax.grid(axis="x", visible=False)
    ax.tick_params(length=0)


def save(fig, name: str) -> Path:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES / f"{name}.png"
    fig.savefig(path)
    if matplotlib.get_backend().lower() != "agg":
        plt.show()
    plt.close(fig)
    return path


def title_height(title: str, subtitle: str = "", wrap: int = 56, sub_wrap: int = 92) -> float:
    """Inches taken by `title_block`, so a figure can be sized to its content."""
    n_title = textwrap.fill(title, wrap).count("\n") + 1
    inches = 0.30 + n_title * 0.36 + 0.14
    if subtitle:
        n_sub = textwrap.fill(subtitle, sub_wrap).count("\n") + 1
        inches += n_sub * 0.22 + 0.22
    return inches


def table_figure(title: str, subtitle: str, headers: list[str], rows: list[list[str]], widths: list[float],
                 *, font: float = 11.5, source_text: str = "", emphasis_col: int | None = None):
    """A plain table drawn as a picture, for slides and reports.

    `widths` are column widths in inches. Cells wrap to their column. The first column
    is bold, and one more column can be bold to carry the point of the table.
    """
    margin = 0.35
    width = sum(widths) + 2 * margin
    scale = width / 9.5
    wrap, sub_wrap = int(56 * scale), int(92 * scale)
    pad = 0.11
    line_h = font * 1.32 / 72

    def fit(text: str, w: float, bold: bool) -> str:
        chars = max(6, int((w - 2 * pad) * 72 / (font * (0.60 if bold else 0.53))))
        return textwrap.fill(str(text), chars)

    head = [fit(h, widths[j], True) for j, h in enumerate(headers)]
    body = [[fit(c, widths[j], j == 0 or j == emphasis_col) for j, c in enumerate(r)] for r in rows]
    head_h = max(c.count("\n") + 1 for c in head) * line_h + 2 * pad
    row_h = [max(c.count("\n") + 1 for c in r) * line_h + 2 * pad for r in body]
    top_h = title_height(title, subtitle, wrap, sub_wrap)
    height = top_h + 0.10 + head_h + sum(row_h) + 0.55

    fig = new_fig(width, height)
    title_block(fig, title, subtitle, wrap, sub_wrap)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    y = height - top_h - 0.10
    x = margin
    for j, text in enumerate(head):
        ax.text(x + pad, y - pad, text, ha="left", va="top", fontsize=font, fontweight="bold",
                color=INK_SOFT, linespacing=1.32)
        x += widths[j]
    y -= head_h
    ax.plot([margin, width - margin], [y, y], color=INK, lw=1.2)
    for i, cells in enumerate(body):
        x = margin
        for j, text in enumerate(cells):
            bold = j == 0 or j == emphasis_col
            ax.text(x + pad, y - pad, text, ha="left", va="top", fontsize=font,
                    fontweight="bold" if bold else "normal", color=INK, linespacing=1.32)
            x += widths[j]
        y -= row_h[i]
        ax.plot([margin, width - margin], [y, y], color=GRID, lw=0.9)
    if source_text:
        source(fig, source_text)
    return fig


def stat_tiles(fig, groups: list[tuple[str, list[tuple[str, str]]]], top: float, bottom: float = 0.07) -> None:
    """Rows of big numbers. Each group is a heading and a list of (number, plain label) tiles."""
    from matplotlib.patches import Rectangle

    ax = fig.add_axes([0.02, bottom, 0.96, top - bottom])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    row_h = 1 / len(groups)
    for r, (heading, tiles) in enumerate(groups):
        y_top = 1 - r * row_h
        ax.text(0.0, y_top - 0.005, heading, fontsize=13, fontweight="bold", color=INK_SOFT, va="top")
        n, gap = len(tiles), 0.018
        w = (1 - gap * (n - 1)) / n
        tile_h = row_h * 0.74
        y0 = y_top - row_h * 0.20 - tile_h
        for k, (value, label) in enumerate(tiles):
            x0 = k * (w + gap)
            ax.add_patch(Rectangle((x0, y0), w, tile_h, facecolor="#f1f0eb", edgecolor="none"))
            ax.add_patch(Rectangle((x0, y0), 0.004, tile_h, facecolor=BLUE, edgecolor="none"))
            ax.text(x0 + 0.018, y0 + tile_h * 0.80, value, fontsize=27, fontweight="bold", va="top", color=INK)
            ax.text(x0 + 0.018, y0 + tile_h * 0.34, textwrap.fill(label, 26), fontsize=11.5, va="top",
                    color=INK_SOFT, linespacing=1.25)
