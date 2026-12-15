#!/usr/bin/env python3
"""Reads: feasibility_drivers.xlsx (through feasibility_plot_functions.py)
Writes: feasibility_drivers.png and feasibility_drivers.pdf
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.legend_handler import HandlerBase
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

import feasibility_plot_functions as base
from feasibility_plot_functions import COLORS, EFS, FS, LEVEL_VALUES, SYMBOL, XLSX, HERE
from plot_style import PANEL_FS

base.OUT = HERE / "feasibility_drivers"         # .png and .pdf, written by base.save
FIG_W = 17                                          # inches, before the crop to 14 wide
FIG_H = 8.39
N_TOP = 6                                           # drivers shown in (b)
SHIFT_B = 0.62                                      # (b) moved left of the radar's twin box, inches
LABEL_ROOM = 1.59                                    # row labels, inches
UNIT = {"h2_start": "year", "scrap_rate": r"$\%$/yr", "ramp": "Mt/yr", "theta_grid_target": "-",   # units in Model/*.mod
        "build_cap": "Mt/yr", "ccs_phi": r"$\%$", "ccoal": "Mt", "legacy": "-", "ng": "Mt"}     # $\%$: the font's own is cramped
RAMP = ("#00441b", "#238b45", "#74c476", "#c7e9c0")           # largest to smallest share
RAMP_STEPS = {2: (0, 3), 3: (0, 2, 3), 4: (0, 1, 2, 3)}       # ramp colours used, by number of levels
RAMP_TEXT = ("white", "white", "black", "black")              # label colour on each ramp colour


class RampKey(HandlerBase):
    """Legend key: the four colours side by side, largest share to smallest."""

    def create_artists(self, legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans):
        w = width / len(RAMP)
        return [Rectangle((-xdescent + k * w, -ydescent), w, height, facecolor=c, edgecolor="none", transform=trans)
                for k, c in enumerate(RAMP)]


# --- (b) Stacked bars ---
def level_shares(feas, axis):
    """Percent of all feasible cells, targets pooled, at each level of the lever."""
    return [100 * (feas[axis] == key).mean() for key, _, _ in LEVEL_VALUES[axis]]


def panel_stacks(ax, levers, raw):
    """One 100% bar per lever, largest driver on top; each segment names its level, largest share first."""
    feas = raw[raw["solve_result"] == "solved"]
    rows = np.arange(len(levers))[::-1]
    for y, axis in zip(rows, levers):
        lv = LEVEL_VALUES[axis]
        ranked = sorted(zip(level_shares(feas, axis), [lab for _, _, lab in lv]), reverse=True)
        left = 0.0
        for (s, lab), c in zip(ranked, RAMP_STEPS[len(lv)]):
            ax.barh(y, s, left=left, height=0.56, color=RAMP[c], edgecolor="white", lw=1.5, gid=f"{axis}|{lab}")
            ax.text(left + s / 2, y, lab, ha="center", va="center", fontsize=FS, color=RAMP_TEXT[c])
            left += s
    ax.set_yticks(rows, [f"{SYMBOL[a]} ({UNIT[a]})" for a in levers], fontsize=FS)
    ax.set_ylim(-0.5, len(levers) - 0.5)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"], fontsize=FS)   # widths are read here now
    ax.tick_params(axis="y", length=0, pad=8)
    ax.tick_params(axis="x", length=5, width=1.2)
    for name in ("top", "right", "left"):
        ax.spines[name].set_visible(False)


# --- Figure ---
def main():
    xl = pd.ExcelFile(XLSX)
    sob = pd.read_excel(xl, "sobol_by_ef")
    raw = pd.read_excel(xl, "raw_matrix", usecols=["solve_result", "avg_emi", *LEVEL_VALUES])
    piv = sob.pivot(index="driver", columns="avg_emi", values="S_T")
    piv = piv.loc[piv.mean(axis=1).sort_values(ascending=False).index]

    fig = plt.figure(figsize=(FIG_W, FIG_H))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1], wspace=0.24)   # tight: just enough for the side labels
    axA = fig.add_subplot(gs[0, 0], projection="radar")
    order = base.panel_radar(fig, axA, piv)

    # unseen axes keep panel (a)'s layout
    axB = fig.add_subplot(gs[0, 1])
    axB.set_xlim(-0.2, 1.2)
    axB.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "", "0.5", "", "1"], fontsize=FS)
    axB.set_xlabel("Parameter value (scaled to range)", fontsize=FS, labelpad=8, alpha=0)
    axB.set_yticks([])
    axB.tick_params(axis="x", length=5, width=1.2, color="none", labelcolor="none")
    axB.patch.set_visible(False)
    for s in axB.spines.values():
        s.set_visible(False)

    # (b) starts SHIFT_B left of the radar's twin box
    axA.apply_aspect()
    pa, pb = axA.get_position(), axB.get_position()
    axB.set_position([pb.x0 + (pb.width - pa.width) / 2 - SHIFT_B / FIG_W, pa.y0, pa.width, pa.height])
    pb = axB.get_position()
    left = LABEL_ROOM / FIG_W
    axS = fig.add_axes([pb.x0 + left, pb.y0, pb.width - 0.74 / FIG_W, pb.height])
    panel_stacks(axS, order[:N_TOP], raw)

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()

    # panel titles on one baseline
    top = max(inv.transform((0, a.get_tightbbox(r).y1))[1] for a in (axA, axB))
    for a, letter in ((axA, "a"), (axB, "b")):
        x = inv.transform((a.get_tightbbox(r).x0, 0))[0]
        fig.text(x, top + 0.015, letter, ha="left", va="bottom", fontsize=PANEL_FS, fontweight="bold")

    # radar axis name under (a), and (b)'s axis name, on the line of the unseen x-axis label
    bbA = axA.get_tightbbox(r)
    xl_bb = axB.xaxis.label.get_window_extent(r)
    y_name = inv.transform((0, (xl_bb.y0 + xl_bb.y1) / 2))[1]
    fig.text(inv.transform(((bbA.x0 + bbA.x1) / 2, 0))[0], y_name, "Total Sobol index",
             ha="center", va="center", fontsize=FS)
    fig.text((axS.get_position().x0 + axS.get_position().x1) / 2, y_name, r"Share of feasible pathways ($\%$)",
             ha="center", va="center", fontsize=FS)

    # one framed legend for both panels, centred under the figure: targets for (a), share colours for (b)
    handles = [Line2D([0], [0], color=COLORS[ef], lw=3.6, solid_capstyle="round") for ef in EFS]
    labels = [rf"$\bar{{\xi}}$ = {ef}" for ef in EFS]
    ramp = Rectangle((0, 0), 1, 1)
    y_leg = min(inv.transform((0, a.get_tightbbox(r).y0))[1] for a in (axA, axB)) - 0.005
    x0 = inv.transform((axA.get_tightbbox(r).x0, 0))[0]
    x1 = inv.transform((axS.get_tightbbox(r).x1, 0))[0]
    fig.legend([*handles, ramp], [*labels, "Share (large to small)"], loc="upper center",
               bbox_to_anchor=((x0 + x1) / 2, y_leg), ncol=4, fontsize=FS, frameon=True, edgecolor="0.2",
               fancybox=False, framealpha=1, columnspacing=2.0, handlelength=2.0, borderpad=0.6,
               handler_map={ramp: RampKey()})
    base.save(fig)


if __name__ == "__main__":
    main()
    base.pause_if_double_clicked()
