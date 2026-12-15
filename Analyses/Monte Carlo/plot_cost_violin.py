#!/usr/bin/env python3
"""Reads: monte_carlo.xlsx (sheet plot_violin)
Writes: cost_violin.png and cost_violin.pdf
"""
import pathlib
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, SIZE_3X1, save, setup   # noqa: E402
XLSX = HERE / "monte_carlo.xlsx"
OUT = HERE / "cost_violin"

setup()

YEARS = [2030, 2035, 2040, 2045]
ROUTES = [("Scrap-EAF", "#56b4e9"), ("H2-DRI", "#1b7837"), ("NG-DRI", "#ffcb00"),
          ("Coal-DRI", "#8c510a"), ("BF-BOF", "#000000")]
N_CELLS = 384                                       # sweep combinations per violin
HALF_W = 0.42                                      # widest bin, in x units (one start year = 1)


def bar(ax, x0, segs, y, hy, rx):
    """One bin as filled segments from x0."""
    segs = [(dx, col) for dx, col in segs if dx > 0]
    if not segs:
        return
    rx = min(rx, sum(dx for dx, _ in segs))
    cap_end = x0 + rx
    x = x0
    for dx, col in segs:
        xs = np.r_[np.linspace(x, min(x + dx, cap_end), 33), x + dx] if x < cap_end else np.array([x, x + dx])
        h = hy * np.sqrt(1 - np.clip((cap_end - xs) / rx, 0, 1) ** 2)
        ax.fill(np.r_[xs, xs[::-1]], np.r_[y + h, (y - h)[::-1]], color=col, lw=0, zorder=3)
        x += dx


def main():
    v = pd.read_excel(XLSX, sheet_name="plot_violin")
    cells, lb = v[v.part == "cell"], v[v.part == "lcop_bin"]
    efs = sorted(cells.avg_emi.unique())
    cmin, cmax = lb.lo.min(), lb.hi.max()
    span = cmax - cmin

    fig, axes = plt.subplots(len(efs), 1, figsize=SIZE_3X1, sharex=True,
                             gridspec_kw=dict(hspace=0.05, left=0.07, right=0.99, top=0.965, bottom=0.05))
    for ax, ef in zip(axes, efs):
        ax.set_xlim(0.35, len(YEARS) + 0.65)
        ax.set_ylim(cmin - 0.2 * span, cmax + 0.16 * span)
        x_per_y = (ax.get_xlim()[1] - ax.get_xlim()[0]) / ax.bbox.width * ax.bbox.height / (ax.get_ylim()[1] - ax.get_ylim()[0])
        for x, yr in enumerate(YEARS, start=1):
            ax.axvline(x, color="0.88", lw=0.6, zorder=0)
            c = cells[(cells.avg_emi == ef) & (cells.h2_start == yr)].iloc[0]
            bl = lb[(lb.avg_emi == ef) & (lb.h2_start == yr)]
            if len(bl):
                scale = HALF_W / bl["count"].max()
                for _, r in bl.iterrows():           # LCOP, filled with the route mix (BF-BOF inner)
                    w = r["count"] * scale
                    sh = [max(r[n], 0) for n, _ in ROUTES]
                    tot = sum(sh) or 1
                    segs = [(w * s / tot, col) for s, (_, col) in zip(sh, ROUTES)]
                    hy = 0.4 * (r.hi - r.lo)
                    bar(ax, x - w, segs, (r.lo + r.hi) / 2, hy, hy * x_per_y)
            n_f = round(c.feasible_pct / 100 * N_CELLS)    # feasible sweep combinations
            ax.text(x, cmin - 0.11 * span, rf"$N_\mathrm{{f}}$ = {n_f}", ha="center", va="center",
                    fontsize=FS, fontweight="bold", color="0.2")
        ax.text(0.015, 0.95, rf"$\bar{{\xi}}$ = {ef}", transform=ax.transAxes, ha="left", va="top",
                fontsize=FS, fontweight="bold", zorder=10)
        if ef == efs[len(efs) // 2]:
            ax.set_ylabel("LCOP (USD/t)")
        ax.grid(axis="y", color="0.94", lw=0.8)
        ax.set_axisbelow(True)
        if ef != efs[-1]:
            ax.tick_params(axis="x", length=0)
        for sp in ax.spines.values():
            sp.set_linewidth(1.4)

    axes[-1].set_xticks(range(1, len(YEARS) + 1), [str(y) for y in YEARS])
    axes[-1].set_xlabel(r"H$_2$ start year")
    handles = [Line2D([0], [0], color=c, lw=6, solid_capstyle="round") for _, c in ROUTES]
    labels = [n.replace("H2", r"H$_2$") for n, _ in ROUTES]
    axes[0].legend(handles, labels, ncol=2, loc="upper right", frameon=True, edgecolor="black",
                   fancybox=False, framealpha=1, fontsize=FS, handlelength=1.8)


    rows = sorted((a for a in fig.axes if a.get_position().width > 0.5), key=lambda a: -a.get_position().y1)
    fig.canvas.draw()
    rend, inv = fig.canvas.get_renderer(), fig.transFigure.inverted()
    x_left = min(inv.transform((t.get_window_extent(rend).x0, 0))[0]       # left edge of the tick labels
                 for a in rows for t in a.get_yticklabels() if t.get_visible() and t.get_text())
    for a, letter in zip(rows, "abc"):
        fig.text(x_left, a.get_position().y1, letter, ha="left", va="top", fontsize=PANEL_FS, fontweight="bold")
    save(fig, OUT, tight=True)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
