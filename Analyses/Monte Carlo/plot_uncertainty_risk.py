#!/usr/bin/env python3
"""Reads: monte_carlo.xlsx (sheet ef1.8)
Writes: uncertainty_risk.png and uncertainty_risk.pdf
"""
import pathlib
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch, PathPatch

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, SIZE_1X2, save, setup   # noqa: E402
XLSX = HERE / "monte_carlo.xlsx"
OUT = HERE / "uncertainty_risk"

setup()

ROUTE_COLOR = {"Scrap-EAF": "#56b4e9", "H2-DRI": "#1b7837", "NG-DRI": "#ffcb00",
               "Coal-DRI": "#8c510a", "BF-BOF": "#000000"}       # as in plot_cost_violin.py
NG_TEXT = "#b38f00"                                              # darker yellow for readable text
ROUTES = {   # column: (label, colour, label colour)
    "share_bof": ("BF-\nBOF", ROUTE_COLOR["BF-BOF"], ROUTE_COLOR["BF-BOF"]),
    "share_scrap": ("Scrap-\nEAF", ROUTE_COLOR["Scrap-EAF"], ROUTE_COLOR["Scrap-EAF"]),
    "share_h2": ("H$_2$-\nDRI", ROUTE_COLOR["H2-DRI"], ROUTE_COLOR["H2-DRI"]),
    "share_ngdri": ("NG-\nDRI", ROUTE_COLOR["NG-DRI"], NG_TEXT),
    "share_cdri": ("Coal-\nDRI", ROUTE_COLOR["Coal-DRI"], ROUTE_COLOR["Coal-DRI"]),
}
INPUTS = {   # column: (label, colour, label colour)
    "scrap_price": ("Scrap", ROUTE_COLOR["Scrap-EAF"], ROUTE_COLOR["Scrap-EAF"]),
    "ccoal_price": ("Coal", ROUTE_COLOR["BF-BOF"], ROUTE_COLOR["BF-BOF"]),
    "ng_price": ("NG", ROUTE_COLOR["NG-DRI"], NG_TEXT),
    "theta_tech": (r"H$_2$", ROUTE_COLOR["H2-DRI"], ROUTE_COLOR["H2-DRI"]),
    "theta_ccs": ("CCS", "#7b5ea7", "#7b5ea7"),
}
ORDER = ["ccoal_price", "scrap_price", "theta_tech", "ng_price", "theta_ccs"]          # panel (b), from the top
YLIM = (-0.7, 4.55)                                     # room below for the mean LCOP arrow, same rows in both panels
MEDIAN_LW = 1.2
BOX = dict(medianprops=dict(color="0.1", lw=MEDIAN_LW), whiskerprops=dict(color="black", lw=0.9),
           capprops=dict(color="black", lw=0.9))


def lcop_by_input(df):
    """Mean LCOP of all runs, and LCOP as each input alone varies (one row per pathway and world)."""
    wide = df.pivot(index="cell_id", columns="draw_id", values="lcop").astype(float)
    draws = df.drop_duplicates("draw_id").set_index("draw_id").loc[wide.columns, list(INPUTS)].astype(float)
    dev = (draws - draws.mean()).values
    slopes = np.linalg.lstsq(np.column_stack([np.ones(len(draws)), dev]), wide.values.T, rcond=None)[0][1:].T
    base = wide.values.mean()
    return base, pd.DataFrame({k: base + np.outer(slopes[:, j], dev[:, j]).ravel() for j, k in enumerate(INPUTS)})


def boxes(ax, data, spec, top_down=None):
    """Horizontal boxes in the given order from the top, else sorted by median; returns the plotting order."""
    order = top_down[::-1] if top_down else data.median().sort_values().index
    stats = [dict(med=data[k].median(), q1=data[k].quantile(0.25), q3=data[k].quantile(0.75),
                  whislo=data[k].quantile(0.05), whishi=data[k].quantile(0.95)) for k in order]
    bp = ax.bxp(stats, positions=range(len(order)), orientation="horizontal", widths=0.5, showfliers=False,
                patch_artist=True, manage_ticks=False, **BOX)
    for box, k in zip(bp["boxes"], order):
        box.set(facecolor=to_rgba(spec[k][1], 0.3), edgecolor="black", lw=0.8)
    ax.set_yticks(range(len(order)), [spec[k][0] for k in order], fontweight="bold")
    for lbl, k in zip(ax.get_yticklabels(), order):
        lbl.set_color(spec[k][2])
    ax.grid(axis="x", color="0.95", lw=0.5)
    ax.set_axisbelow(True)
    return order


def round_boxes(ax, radius_pt=4):
    """Replace each box with a rounded one at the same place (call once limits are final)."""
    fig = ax.figure
    fig.canvas.draw()
    inv = ax.transData.inverted()
    (x0, y0), (x1, y1) = inv.transform([(0, 0), (1, 1)])
    dx, dy = abs(x1 - x0), abs(y1 - y0)                # data units per pixel
    aspect = dy / dx
    r_px = radius_pt * fig.dpi / 72
    for box in [p for p in ax.patches if type(p) is PathPatch]:
        e = box.get_path().get_extents()
        r = min(r_px * dx, e.width / 2, e.height / (2 * aspect))
        ax.add_patch(FancyBboxPatch((e.x0, e.y0), e.width, e.height, boxstyle=f"round,pad=0,rounding_size={r}",
                                    mutation_aspect=aspect, facecolor=box.get_facecolor(), edgecolor="black",
                                    linewidth=0.8, zorder=box.get_zorder()))
        box.remove()


def main():
    cols = ["cell_id", "draw_id", "solve_result", "lcop", *INPUTS, *ROUTES]
    df = pd.read_excel(XLSX, sheet_name="ef1.8", usecols=cols)
    df = df[df.solve_result == "solved"]
    shares = 100 * df[list(ROUTES)].astype(float)
    base, lcop = lcop_by_input(df)
    print(f"{len(df)} runs; shares P5/P25/P50/P75/P95:")
    print(shares.quantile([.05, .25, .5, .75, .95]).round(1).to_string())
    print(f"mean LCOP {base:.1f}; LCOP by input, P5/P25/P50/P75/P95:")
    print(lcop.quantile([.05, .25, .5, .75, .95]).round(1).to_string())

    fig, (axA, axB) = plt.subplots(1, 2, figsize=SIZE_1X2)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.93, bottom=0.12, wspace=0.16)   # equal axes and label gutters
    boxes(axA, shares, ROUTES)
    axA.set_xlim(-3, 70)
    axA.set_xlabel(r"2050 route share ($\%$)")
    boxes(axB, lcop, INPUTS, top_down=ORDER)
    axB.axvline(base, color="0.6", lw=0.6, ls=(0, (4, 3)), zorder=1)             # thin dashed mean line
    axB.annotate("Mean LCOP", xy=(base, 0.055), xycoords=("data", "axes fraction"),   # arrow onto the line
                 xytext=(base - 6, 0.055), textcoords=("data", "axes fraction"), ha="right", va="center",
                 fontsize=FS, zorder=6, arrowprops=dict(arrowstyle="-|>", color="0.2", lw=1.2,
                                                       shrinkA=4, shrinkB=1))
    axB.set_xlabel("LCOP across sampled price range (USD/t)")
    for ax, letter in zip((axA, axB), "ab"):
        ax.set_ylim(*YLIM)
        ax.set_title(letter, loc="left", fontsize=PANEL_FS, fontweight="bold")
        for sp in ax.spines.values():
            sp.set_linewidth(1.4)
        round_boxes(ax)
    handles = [Patch(facecolor=(0.6, 0.6, 0.6, 0.35), edgecolor="black", lw=0.8), Line2D([], [], color="0.1", lw=MEDIAN_LW),
               Line2D([], [], color="black", lw=0.9, marker="|", ms=9, mew=0.9)]
    axB.legend(handles, ["P25-P75", "Median", "P5-P95"], loc="lower right",
               frameon=True, edgecolor="black", fancybox=False, framealpha=1, fontsize=FS)

    save(fig, OUT)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
