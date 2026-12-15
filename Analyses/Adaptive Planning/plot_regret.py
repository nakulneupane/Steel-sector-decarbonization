#!/usr/bin/env python3
"""Reads: inaction.xlsx (sheet regret_by_cohort)
Writes: regret.png and regret.pdf
"""
import pathlib
import sys

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.legend_handler import HandlerTuple
from matplotlib.patches import Patch

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, SIZE_1X2, save, setup   # noqa: E402
XLSX = HERE / "inaction.xlsx"
OUT = HERE / "regret"

setup()

LAST = {"2030-34": 1, "2035-39": 2, "2040-44": 3, "2045-49": 4}   # reviews that can still learn something
BARS = [  # (plan in the workbook, short name, all reviews?, colour for panel a); all reviews = hatched
    ("act (H2 from 2030)", "Act", False, "#264653"),
    ("act (H2 from 2030)", "Act", True, "#264653"),
    ("inaction (no H2)", "Wait", False, "#c0623a"),
    ("inaction (no H2)", "Wait", True, "#c0623a"),
]
HATCH = "///"
ASSETS = [  # (label, colour, stranded columns: present value at 2025)
    ("Conventional routes", "#264653", ["str_conv_pv_B", "str_othchain_pv_B", "str_scrapchain_pv_B"]),
    (r"H$_2$-DRI plants", "#1b7837", ["str_h2dri_pv_B"]),
    ("Electrolyser + RE", "#8cc084", ["str_h2supply_pv_B"]),
    ("CCS", "#8e6bb8", ["str_ccs_pv_B"]),
]
WIDTH = 0.19
XOFF = [-1.5 * WIDTH - 0.015, -0.5 * WIDTH - 0.005, 0.5 * WIDTH + 0.005, 1.5 * WIDTH + 0.015]



def value(r, plan, cohort, full, cols):
    s = r[(r.plan == plan) & (r.cohort == cohort)].set_index("n_reviews")
    return sum(s.loc[LAST[cohort] if full else 0, c] for c in cols)


def bar_labels(ax, ymax):
    """Under each group: plan names; the legend carries no review / all reviews."""
    for k in range(len(LAST)):
        for j in (0, 2):
            ax.text(k + (XOFF[j] + XOFF[j + 1]) / 2, -0.035 * ymax, BARS[j][1], ha="center", va="top",
                    fontsize=FS)


def style(ax, ylabel):
    ax.set_xticks(range(len(LAST)), list(LAST))
    ax.tick_params(axis="x", length=0, pad=26)
    ax.set_xlabel(r"H$_2$ arrival")
    ax.set_ylabel(ylabel)
    ax.set_xlim(-0.55, len(LAST) - 0.45)
    ax.grid(axis="y", color="0.92", lw=0.6)
    ax.set_axisbelow(True)


def panel_regret(ax, r):
    for k, cohort in enumerate(LAST):
        for (plan, _, full, colour), dx in zip(BARS, XOFF):
            v = value(r, plan, cohort, full, ["regret_mean"])
            ax.bar(k + dx, v, WIDTH, color=colour, lw=0, zorder=2, hatch=HATCH if full else None,
                   edgecolor="white")
            ax.text(k + dx, v + 0.6, f"{v:.0f}", ha="center", va="bottom", fontsize=FS)
    ymax = 58
    ax.set_ylim(0, ymax)
    bar_labels(ax, ymax)
    style(ax, "Mean regret (USD/t)")
    colours = [BARS[0][3], BARS[2][3]]                  # act, wait
    solid = tuple(Patch(facecolor=c, edgecolor="white") for c in colours)
    hatched = tuple(Patch(facecolor=c, hatch=HATCH, edgecolor="white") for c in colours)
    ax.legend([solid, hatched], ["No review", "Review"], handler_map={tuple: HandlerTuple(ndivide=None, pad=0.15)},
              loc="upper left", frameon=True, edgecolor="black", fancybox=False, framealpha=1, fontsize=FS,
              handleheight=1.2, handlelength=3.0)


def panel_stranded(ax, r):
    for k, cohort in enumerate(LAST):
        for (plan, _, full, _), dx in zip(BARS, XOFF):
            bottom = 0.0
            for _, colour, cols in ASSETS:
                v = value(r, plan, cohort, full, cols)
                ax.bar(k + dx, v, WIDTH, bottom=bottom, color=colour, lw=0, zorder=2,
                       hatch=HATCH if full else None, edgecolor="white")
                bottom += v
            ax.text(k + dx, bottom + 2, f"{bottom:.0f}", ha="center", va="bottom", fontsize=FS)
    ymax = 245                                          # headroom for the legend
    ax.set_ylim(0, ymax)
    bar_labels(ax, ymax)
    style(ax, "Mean stranded capital (bn USD)")
    review_legend(ax, [Patch(facecolor=c) for _, c, _ in ASSETS], [l for l, _, _ in ASSETS])


def review_legend(ax, handles, labels):
    """Same in both panels: optional colour entries, then solid = no review, hatched = review."""
    blank = Patch(facecolor="none", edgecolor="none")   # text-only legend rows
    ax.legend(handles + [blank, blank], labels + ["Solid: no review", "Hatched: review"], loc="upper left",
              ncol=2, frameon=True, edgecolor="black", fancybox=False, framealpha=1, fontsize=FS,
              handleheight=1.2, handlelength=0 if not handles else 1.2, handletextpad=0.5, columnspacing=0.8, borderpad=0.3,
              borderaxespad=0.3)


def main():
    r = pd.read_excel(XLSX, sheet_name="regret_by_cohort")
    fig, (axA, axB) = plt.subplots(1, 2, figsize=SIZE_1X2,
                                   gridspec_kw=dict(wspace=0.2, left=0.06, right=0.99, top=0.93, bottom=0.18))
    panel_regret(axA, r)
    panel_stranded(axB, r)
    for ax, letter in ((axA, "a"), (axB, "b")):
        ax.set_title(letter, loc="left", fontsize=PANEL_FS, fontweight="bold", pad=10)
        for sp in ax.spines.values():
            sp.set_linewidth(1.4)
    save(fig, OUT)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
