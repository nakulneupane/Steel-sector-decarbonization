#!/usr/bin/env python3
"""Shared figure fonts and canvas sizes, imported by the plot scripts."""
import os
import time

import matplotlib.pyplot as plt

FS = 16                                             # every label, tick, legend and annotation
PANEL_FS = 22                                       # bold panel letters
SIZE_1X2 = (14, 6.5)                                # inches: two panels side by side, and one wide panel
SIZE_1X3 = (14, 5)
SIZE_3X1 = (14, 14.5)
SIZE_SMALL = (7, 4.8)


def setup(**extra):
    plt.rcParams.update({"font.family": "Source Code Pro", "font.size": FS,
                         "mathtext.fontset": "dejavusans", "figure.dpi": 150, "pdf.fonttype": 42, **extra})


def save(fig, out, dpi=300, tight=False):
    """Write out.png and out.pdf, optionally cropped to the content."""
    crop = dict(bbox_inches="tight", pad_inches=0.05) if tight else {}
    for ext in ("png", "pdf"):
        tmp = f"{out}.tmp.{ext}"
        fig.savefig(tmp, dpi=dpi, facecolor="white", **crop)
        for _ in range(20):
            try:
                os.replace(tmp, f"{out}.{ext}")
                break
            except OSError:
                time.sleep(0.5)
    print("written:", f"{out}.png / .pdf")
