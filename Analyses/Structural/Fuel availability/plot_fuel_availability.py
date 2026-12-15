#!/usr/bin/env python3
"""Reads: fuel_availability.xlsx (sheet by_level)
Writes: fuel_availability.png and fuel_availability.pdf
"""
import pathlib
import sys

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))                    # Analyses/: run_helpers.py, plot_style.py
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, SIZE_SMALL, save, setup   # noqa: E402
XLSX = HERE / "fuel_availability.xlsx"
OUT = HERE / "fuel_availability"

setup()

EFS = [1.6, 1.8, 2.0]
COLORS = {1.6: "#264653", 1.8: "#377eb8", 2.0: "#e76f51"}
FUELS = {"Natural gas": "coal", "Coking coal": "gas"}   # fuel: name of the other fuel in the legend
SIZE_2X1 = (SIZE_SMALL[0], 8)                       # column width, so text matches the paper's other figures
DASHED = (0, (3, 1.8))
GREY = "0.35"
LW = 3                                              # whisker line width
DOT = 7                                             # whisker end circle size
OFFSET = 0.02                                       # vertical shift of each whisker from its target


def whisker(df, fuel, ef, other):
    d = df[(df.fuel == fuel) & (df.avg_emi == ef) & (df.other_level == other)].set_index("level")
    return d.loc["scarce", "feasible_pct"], d.loc["abundant", "feasible_pct"]


def panel(ax, df, letter, fuel):
    other_name = FUELS[fuel]
    for ef in EFS:
        for other, ls, shift in (("abundant", "-", OFFSET), ("scarce", DASHED, -OFFSET)):
            lo, hi = whisker(df, fuel, ef, other)
            ax.plot([lo, hi], [ef + shift] * 2, color=COLORS[ef], lw=LW, ls=ls, marker="o", ms=DOT, mew=0, zorder=3)
            print(f"{fuel:12s} {ef} {other_name} {other:8s}: {lo:.2f} -> {hi:.2f}")

    ax.legend(handles=[Line2D([0], [0], color=GREY, lw=LW, label=f"Abundant {other_name}"),
                       Line2D([0], [0], color=GREY, lw=LW, ls=DASHED, label=f"Scarce {other_name}")],
              loc="lower right", frameon=True, edgecolor="0.2", fancybox=False, framealpha=1, fontsize=FS,
              labelcolor="black", handlelength=2.2, handletextpad=0.6, borderaxespad=0.5, labelspacing=0.3)

    ax.set_xlim(-1.5, 70)                            # a small margin keeps the lowest circle off the axis
    ax.xaxis.set_major_locator(FixedLocator(range(0, 71, 10)))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_ylabel(r"$\bar{\xi}$", labelpad=10, rotation=0, va="center")   # upright: the symbol reads badly sideways
    ax.set_title(letter, loc="left", fontsize=PANEL_FS, fontweight="bold", pad=10)
    ax.grid(which="major", color="0.95", lw=0.5)
    ax.set_axisbelow(True)
    for s in ax.spines.values():                     # boxed on all four sides
        s.set_linewidth(1.4)
    ax.tick_params(which="major", width=1.2, length=5)


def main():
    df = pd.read_excel(XLSX, sheet_name="by_level")
    fig, axes = plt.subplots(2, 1, figsize=SIZE_2X1, sharex=True, sharey=True)
    for ax, letter, fuel in zip(axes, "ab", FUELS):
        panel(ax, df, letter, fuel)

    ax = axes[0]
    ax.set_ylim(1.5, 2.1)
    ax.yaxis.set_major_locator(FixedLocator(EFS))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1f}"))
    axes[1].set_xlabel("Percentage of feasible scenarios", labelpad=8)

    fig.tight_layout(pad=0.3, h_pad=1.2)             # fill the canvas, whose width keeps the text size
    save(fig, OUT)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
