#!/usr/bin/env python3
"""Reads: feasibility_drivers.xlsx (sheets sobol_by_ef, raw_matrix), supply/*.mod
Writes: nothing itself; panel functions used by plot_feasibility_drivers.py
"""
import os
import pathlib
import sys
import re
import time

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import RegularPolygon
from matplotlib.path import Path
from matplotlib.projections import register_projection
from matplotlib.projections.polar import PolarAxes
from matplotlib.spines import Spine
from matplotlib.transforms import Affine2D

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
from plot_style import FS, PANEL_FS, setup   # noqa: E402
XLSX = HERE / "feasibility_drivers.xlsx"
SUPPLY = HERE / "supply"
OUT = HERE / "feasibility_drivers"                   # .png and .pdf
ROW_SHADE = ("#e8eef3", "#f6efe4")                  # alternating row bands in (b)

setup()

EFS = [1.6, 1.8, 2.0]                               # emission targets, tCO2/tCS
COLORS = {1.6: "#264653", 1.8: "#377eb8", 2.0: "#e76f51"}

# driver name in sobol_by_ef -> raw_matrix column
DRIVER_TO_AXIS = {
    "Build budget": "build_cap", "Scrap growth": "scrap_rate", "H2 start year": "h2_start",
    "Coking-coal supply": "ccoal", "Grid learning": "theta_grid_target",
    "Legacy retirement": "legacy", "H2 supply ramp": "ramp", "NG supply": "ng",
    "CCS deployment": "ccs_phi",
}
SYMBOL = {
    "h2_start": r"$t_{\mathrm{H}_2}$", "ramp": r"$r_{\mathrm{H}_2}$", "scrap_rate": r"$g_{\mathrm{s}}$",
    "theta_grid_target": r"$\theta_{\mathrm{grid}}$", "ccoal": r"$Q_{\mathrm{cc}}$",
    "ng": r"$Q_{\mathrm{ng}}$", "ccs_phi": r"$\phi_{\mathrm{CCS}}$", "build_cap": r"$B$",
    "legacy": r"$\ell$",
}


def cap_2050(stem, param):
    """2050 value (Mt) of a supply trajectory in supply/<stem>.mod."""
    txt = (SUPPLY / f"{stem}.mod").read_text(encoding="utf-8")
    return float(re.search(rf"let {param}\[2050\]\s*:=\s*([\d.]+)", txt).group(1)) / 1e6


NG_STEM = {"scarce": "ng_bau", "midlow": "ng_midlow", "midhigh": "ng_midhigh", "abundant": "ng_policy"}
SUPPLY_LEVELS = ("scarce", "midlow", "midhigh", "abundant")

# (level in raw_matrix, numeric value, end label)
LEVEL_VALUES = {
    "h2_start": [(y, y, str(y)) for y in (2030, 2035, 2040, 2045)],
    "scrap_rate": [(0.04, 4, "4"), (0.05, 5, "5"), (0.06, 6, "6"), (0.07, 7, "7")],
    "ramp": [("low", 0.25, "0.25"), ("medium", 0.5, "0.5"), ("high", 0.75, "0.75")],
    "theta_grid_target": [(0.25, 0.25, "0.25"), (0.5, 0.5, "0.5"), (0.75, 0.75, "0.75")],
    "ccoal": [(k, cap_2050(f"ccoal_{k}", "ccoal_cap"), f"{cap_2050(f'ccoal_{k}', 'ccoal_cap'):.0f}")
              for k in SUPPLY_LEVELS],
    "ccs_phi": [(0.0, 0, "0"), (0.05, 5, "5"), (0.1, 10, "10"), (0.25, 25, "25")],
    "build_cap": [("tight", 20, "20"), ("mid", 30, "30")],
    "legacy": [("run-life", 0, "eol"), ("mandated-phaseout", 1, "po")],   # end of life / phase-out
    "ng": [(k, cap_2050(NG_STEM[k], "n5_ng_cap"), f"{cap_2050(NG_STEM[k], 'n5_ng_cap'):.1f}")
           for k in SUPPLY_LEVELS],
}


# --- Radar projection ---
def radar_factory(num_vars):
    theta = np.linspace(0, 2 * np.pi, num_vars, endpoint=False)

    class RadarTransform(PolarAxes.PolarTransform):
        def transform_path_non_affine(self, path):
            if path._interpolation_steps > 1:
                path = path.interpolated(num_vars)
            return Path(self.transform(path.vertices), path.codes)

    class RadarAxes(PolarAxes):
        name = "radar"
        PolarTransform = RadarTransform

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.set_theta_zero_location("N")
            self.set_theta_direction(-1)

        def fill(self, *args, closed=True, **kwargs):
            return super().fill(*args, closed=closed, **kwargs)

        def plot(self, *args, **kwargs):
            lines = super().plot(*args, **kwargs)
            for line in lines:
                x, y = line.get_data()
                if x[0] != x[-1]:
                    line.set_data(np.append(x, x[0]), np.append(y, y[0]))
            return lines

        def _gen_axes_patch(self):
            return RegularPolygon((0.5, 0.5), num_vars, radius=0.5, edgecolor="k")

        def _gen_axes_spines(self):
            spine = Spine(self, "circle", Path.unit_regular_polygon(num_vars))
            spine.set_transform(Affine2D().scale(0.5).translate(0.5, 0.5) + self.transAxes)
            return {"polar": spine}

    register_projection(RadarAxes)
    return theta


THETA = radar_factory(len(DRIVER_TO_AXIS))


# --- (a) Radar ---
def panel_radar(fig, ax, piv):
    """Spokes ordered clockwise by mean S_T; returns that order for panel (b)."""
    order = [DRIVER_TO_AXIS[d] for d in piv.index]
    r_max = 0.1 + 0.2 * np.ceil((piv.values.max() - 0.1) / 0.2)   # frame on the 0.2 ring spacing (0.9)
    rings = np.arange(0.1, r_max - 1e-9, 0.2)        # 0.1, 0.3, 0.5, 0.7 inside the frame
    ax.set_ylim(0, r_max)
    ax.set_rgrids(rings, labels=[""] * len(rings))
    ax.yaxis.grid(color="0.85", lw=0.7)
    ax.xaxis.grid(color="0.75", lw=0.9)
    ax.spines["polar"].set_color("0.15")
    ax.spines["polar"].set_linewidth(2.2)

    for j, ef in enumerate(EFS):
        v = piv[ef].values
        ax.fill(THETA, v, color=COLORS[ef], alpha=0.14, zorder=2 + j)
        ax.plot(THETA, v, color=COLORS[ef], lw=2.8, zorder=5 + j, clip_on=False)

    ang = THETA[order.index("ng")]
    box = dict(facecolor="white", edgecolor="0.45", lw=0.8, boxstyle="round,pad=0.2")
    # Ring values horizontal, in one column just left of the gas spoke; each sits on its own ring
    to_ax = ax.transData + ax.transAxes.inverted()
    x0 = to_ax.transform((ang, rings[1]))[0] - 0.03
    for r in rings[1:]:
        ring = to_ax.transform([(t, r) for t in np.append(THETA, THETA[0])])
        ys = [p[1] + (q[1] - p[1]) * (x0 - p[0]) / (q[0] - p[0])
              for p, q in zip(ring[:-1], ring[1:]) if p[0] != q[0] and min(p[0], q[0]) <= x0 <= max(p[0], q[0])]
        ax.text(x0, max(ys), f"{r:.1f}", transform=ax.transAxes, ha="center", va="center",
                fontsize=FS, zorder=30, bbox=box)

    # spoke labels: symbols only
    ax.set_thetagrids(np.degrees(THETA), [SYMBOL[a] for a in order])
    ax.tick_params(axis="x", pad=8)                  # symbols close to the outer corners
    for lbl in ax.get_xticklabels():
        lbl.set_fontsize(FS)
    return order


# --- (b) Mean lever value ---
def panel_levels(fig, ax, order, raw):
    """One row per lever, scaled to 0-1; sticks run from the mean of the levels."""
    feas = raw[raw["solve_result"] == "solved"]
    rows = np.arange(len(order))[::-1]
    dy = {1.6: 0.17, 1.8: 0.0, 2.0: -0.17}
    for y, axis in zip(rows, order):
        lv = LEVEL_VALUES[axis]
        vals = np.array([v for _, v, _ in lv], dtype=float)
        lo, hi = vals.min(), vals.max()
        norm = lambda v: (v - lo) / (hi - lo)
        ax.axhspan(y - 0.5, y + 0.5, color=ROW_SHADE[int(y) % 2], lw=0, zorder=0)    # row band
        ax.hlines(y, 0, 1, color="0.85", lw=5, zorder=1)                         # track
        for _, v, _ in lv:                                                       # level ticks
            ax.plot(norm(v), y, marker="|", ms=11, mew=1.2, color="0.55", zorder=1.5)
        ax.text(-0.03, y, lv[0][2], ha="right", va="center", fontsize=FS, color="black")
        ax.text(1.03, y, lv[-1][2], ha="left", va="center", fontsize=FS, color="black")
        x0 = norm(vals.mean())
        ax.plot([x0, x0], [y - 0.3, y + 0.3], color="0.15", lw=2.8, zorder=2)    # mean of levels
        for ef in EFS:
            f = feas[feas["avg_emi"] == ef][axis]
            if len(f) == 0:
                continue
            x = norm(sum(v * (f == key).mean() for key, v, _ in lv))
            ax.plot([x0, x], [y + dy[ef]] * 2, color=COLORS[ef], lw=3.6, solid_capstyle="round",
                    zorder=3)                        # stick only, no end marker
    ax.set_yticks(rows, [SYMBOL[a] for a in order], fontsize=FS)
    ax.set_ylim(-0.5, len(order) + 0.55)              # bottom band meets the axis; room on top for the cues
    n, cue = len(order) + 0.02, dict(va="center", fontsize=FS - 3, color="black", linespacing=1.1)
    ax.text(-0.17, n, "\u2190 increases\n  feasibility", ha="left", **cue)     # side the marker leans to
    ax.text(1.17, n, "increases \u2192\nfeasibility  ", ha="right", **cue)
    ax.text(0.5, n, "no effect at \u2503", ha="center", **cue)                 # names the mean-of-levels tick
    ax.set_xlim(-0.2, 1.2)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "", "0.5", "", "1"], fontsize=FS)
    ax.set_xlabel("Parameter value (scaled to range)", fontsize=FS, labelpad=8)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.tick_params(axis="x", length=5, width=1.2)
    for s in ax.spines.values():                     # boxed on all four sides
        s.set_linewidth(1.4)


# --- Figure ---
def save(fig):
    for ext in ("png", "pdf"):
        tmp = f"{OUT}.tmp.{ext}"               # write then swap: the target may be open in a viewer
        fig.savefig(tmp, dpi=300, bbox_inches="tight", pad_inches=0.05, facecolor="white")
        for _ in range(20):
            try:
                os.replace(tmp, f"{OUT}.{ext}")
                break
            except OSError:
                time.sleep(0.5)
    print("written:", f"{OUT}.png / .pdf")


def main():
    xl = pd.ExcelFile(XLSX)
    sob = pd.read_excel(xl, "sobol_by_ef")
    raw = pd.read_excel(xl, "raw_matrix", usecols=["solve_result", "avg_emi", *LEVEL_VALUES])
    piv = sob.pivot(index="driver", columns="avg_emi", values="S_T")
    piv = piv.loc[piv.mean(axis=1).sort_values(ascending=False).index]

    fig = plt.figure(figsize=(15, 7.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1], wspace=0.24)   # tight: just enough for the side labels
    axA = fig.add_subplot(gs[0, 0], projection="radar")
    order = panel_radar(fig, axA, piv)
    axB = fig.add_subplot(gs[0, 1])
    panel_levels(fig, axB, order, raw)

    # (b) gets the radar's box
    axA.apply_aspect()
    pa, pb = axA.get_position(), axB.get_position()
    axB.set_position([pb.x0 + (pb.width - pa.width) / 2, pa.y0, pa.width, pa.height])

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()

    # panel titles on one baseline
    top = max(inv.transform((0, a.get_tightbbox(r).y1))[1] for a in (axA, axB))
    for a, letter in ((axA, "a"), (axB, "b")):
        x = inv.transform((a.get_tightbbox(r).x0, 0))[0]
        fig.text(x, top + 0.015, letter, ha="left", va="bottom", fontsize=PANEL_FS, fontweight="bold")

    # radar axis name under (a), on the same line as (b)'s x-axis label
    bbA = axA.get_tightbbox(r)
    xl_bb = axB.xaxis.label.get_window_extent(r)
    fig.text(inv.transform(((bbA.x0 + bbA.x1) / 2, 0))[0],
             inv.transform((0, (xl_bb.y0 + xl_bb.y1) / 2))[1],
             "Total Sobol index", ha="center", va="center", fontsize=FS)

    # one framed legend for both panels, centred under the figure
    handles = [Line2D([0], [0], color=COLORS[ef], lw=3.6, solid_capstyle="round") for ef in EFS]
    labels = [rf"$\bar{{\xi}}$ = {ef}" for ef in EFS]
    y_leg = min(inv.transform((0, a.get_tightbbox(r).y0))[1] for a in (axA, axB)) - 0.005
    x0 = inv.transform((axA.get_tightbbox(r).x0, 0))[0]
    x1 = inv.transform((axB.get_tightbbox(r).x1, 0))[0]
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=((x0 + x1) / 2, y_leg),
               ncol=len(handles), fontsize=FS, frameon=True, edgecolor="0.2", fancybox=False,
               framealpha=1, columnspacing=2.0, handlelength=2.0, borderpad=0.6)
    save(fig)


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
