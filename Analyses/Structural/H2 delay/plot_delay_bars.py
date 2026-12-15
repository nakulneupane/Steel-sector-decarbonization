#!/usr/bin/env python3
"""Reads: delay.xlsx (sheet feasible_cells), ../Feasibility drivers/feasibility_drivers.xlsx (sheet raw_matrix)
Writes: delay_bars.png and delay_bars.pdf
"""
import pathlib
import sys

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import LogFormatterMathtext, NullFormatter

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, SIZE_1X3, save, setup   # noqa: E402
XLSX = HERE / "delay.xlsx"
SWEEP = HERE.parent / "Feasibility drivers" / "feasibility_drivers.xlsx"
OUT = HERE / "delay_bars"

setup(**{"hatch.color": "0.6", "axes.formatter.min_exponent": 2})  # 10 stays 10; 100 -> 10^2

YEARS = [2030, 2035, 2040, 2045]
EFS = [1.6, 1.8, 2.0]
BAR_W = 2.0                                         # years: the 2035 bar ends at 2036
FEASIBLE_COLOUR = "#2f4a66"
LCOP_COLOUR = "#f08a5d"
LCOP_TICK_COLOUR = "#c0542a"                        # darker than the line: coral text is hard to read on white
LEVERS = ["ccoal", "ng", "scrap_rate", "theta_grid_target", "ramp", "build_cap", "legacy", "ccs_phi"]


def matched_lcop(r):
    """Median LCOP by start year, over scenarios feasible at each start year with any feasible scenario."""
    out = {}
    for ef, s in r.groupby("avg_emi"):
        p = s.pivot_table(index=LEVERS, columns="h2_start", values="lcop").dropna()
        out[ef] = p.median()
    return out


def main():
    g = pd.read_excel(XLSX, sheet_name="feasible_cells")
    r = pd.read_excel(SWEEP, sheet_name="raw_matrix", usecols=["avg_emi", "h2_start", "solve_result", "lcop", *LEVERS])
    r = r[r.solve_result == "solved"].assign(lcop=lambda d: pd.to_numeric(d.lcop))
    lcop = matched_lcop(r)
    lo = min(v.min() for v in lcop.values())
    hi = max(v.max() for v in lcop.values())
    pad = 0.15 * (hi - lo)
    bottom = 10
    x_lo, x_hi = YEARS[0] - BAR_W / 2 - 0.5, YEARS[-1] + BAR_W / 2 + 0.5

    fig, axes = plt.subplots(1, 3, figsize=SIZE_1X3, sharey=True,
                             gridspec_kw=dict(wspace=0.04, left=0.07, right=0.93, top=0.91, bottom=0.16))
    twins = []
    for k, (ax, ef) in enumerate(zip(axes, EFS)):
        s = g[g.avg_emi == ef].set_index("h2_start").loc[YEARS, "feasible_cells"]
        live = s[s > 0]
        ax.bar(live.index, live.values - bottom, BAR_W, bottom=bottom, color=FEASIBLE_COLOUR, lw=0, zorder=2)
        if len(live) < len(s):                               # start years with no feasible combination
            x0 = live.index[-1] + BAR_W / 2
            ax.axvspan(x0, x_hi, facecolor="white", hatch="///", edgecolor="0.6", lw=0, zorder=1)
            ax.text((x0 + x_hi) / 2, 550, "not feasible\nwith any\ncombination", ha="center", va="center",
                    fontsize=FS, zorder=6, bbox=dict(facecolor="white", edgecolor="0.4", lw=0.8, boxstyle="round,pad=0.35"))
        tw = ax.twinx()
        m = lcop[ef]
        tw.plot(m.index, m.values, color=LCOP_COLOUR, lw=2.6, marker="o", ms=8, zorder=3)
        tw.set_ylim(lo - pad, hi + pad)
        if k == len(EFS) - 1:
            tw.set_ylabel("LCOP (USD/t)")
        else:
            tw.tick_params(labelright=False, right=False)
        tw.tick_params(axis="y", colors=LCOP_TICK_COLOUR)
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(LogFormatterMathtext())  # 100 -> 10^2, in the tick font
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.tick_params(axis="y", which="both", colors=FEASIBLE_COLOUR, left=k == 0)  # outer edges only
        ax.set_xticks(YEARS)
        ax.set_xlim(x_lo, x_hi)
        ax.set_ylim(bottom, 2e5)                             # headroom for the label and legend
        ax.set_xlabel("Hydrogen start year")
        ax.grid(axis="y", color="0.93", lw=0.7)
        ax.set_axisbelow(True)
        for sp in list(ax.spines.values()) + list(tw.spines.values()):
            sp.set_linewidth(1.4)
        ax.set_title("abc"[k], loc="left", fontsize=PANEL_FS, fontweight="bold")
        tw.text(0.03, 0.96, rf"$\bar{{\xi}}$ = {ef:.1f}", transform=ax.transAxes, ha="left", va="top",
                fontsize=FS, fontweight="bold", zorder=10)
        twins.append(tw)
    axes[0].set_ylabel("No. of feasible combinations")
    handles = [Patch(facecolor=FEASIBLE_COLOUR), Line2D([], [], color=LCOP_COLOUR, lw=2.6, marker="o", ms=8)]
    twins[1].legend(handles, ["Feasible combinations", "Median LCOP"], loc="upper right", bbox_to_anchor=(0.99, 0.87),
                    frameon=True, edgecolor="0.2", fancybox=False, framealpha=1, fontsize=FS)

    save(fig, OUT)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
