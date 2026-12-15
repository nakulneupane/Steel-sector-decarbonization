#!/usr/bin/env python3
"""Reads: results/cbam_<target>_<year>.xlsx (runs run_cbam.py for the missing years)
Writes: results/cbam_<target>_<year>.xlsx and cbam_by_year.xlsx (sheets by_year, first_year, detail)
"""
import argparse
import pathlib
import subprocess
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402

YEARS = list(range(2050, 2024, -1))
RESULTS = HERE / "results"
OUT = HERE / "cbam_by_year.xlsx"
NAMES = {"both": "BF-BOF and DRI-EAF", "bof": "BF-BOF only", "dri": "DRI-EAF only"}


def path(target, year):
    return RESULTS / f"cbam_{target}_{year}.xlsx"


LEVER_COLS = ["ccoal", "ng", "h2_start", "scrap_rate", "ramp", "build_cap", "legacy", "ccs_phi"]
ANCHORS = list(range(2050, 2024, -5))                       # solved first, every 5 years


def run_year(target, year, jobs):
    """Solve one year, carrying over from the nearest later year already in results/."""
    cmd = [sys.executable, str(HERE / "run_cbam.py"), "--year", str(year), "--target", target, "-j", str(jobs)]
    later = [y for y in range(year + 1, 2051) if path(target, y).exists()]
    print(f"===== {NAMES[target]}, {year}" + (f" (carry-over from {later[0]})" if later else ""), flush=True)
    if later:
        rc = subprocess.call(cmd + ["--carry-from", str(later[0])])
        if rc != 3:
            return rc
        print(f"{target} {year}: carry-over check failed, solving in full", flush=True)
    return subprocess.call(cmd)


def feasible_set(target, year):
    f = pd.read_excel(path(target, year), usecols=LEVER_COLS + ["feasible"])
    key = f[LEVER_COLS].astype(str).agg("|".join, axis=1)
    return frozenset(key[f.feasible == 1])


def ensure(target, year, jobs):
    if not path(target, year).exists():
        rc = run_year(target, year, jobs)
        if rc != 0:
            raise SystemExit(f"{target} {year} failed with exit code {rc}")


def fill(target, a, b, jobs):
    """Years strictly between a and b: copied if both ends match, else the middle year is solved."""
    if b - a <= 1:
        return
    todo = [y for y in range(a + 1, b) if not path(target, y).exists()]
    if not todo:
        return
    if feasible_set(target, a) == feasible_set(target, b):
        src = pd.read_excel(path(target, b))
        for y in todo:
            out = src.copy()
            out["test_year"] = y
            out["decided"] = f"same as {a} and {b}"
            tmp = path(target, y).with_suffix(".tmp.xlsx")
            out.to_excel(tmp, sheet_name="cells", index=False)
            tmp.replace(path(target, y))
        print(f"===== {NAMES[target]}, {a + 1}-{b - 1}: same feasible set as {a} and {b}, copied", flush=True)
        return
    m = (a + b) // 2
    ensure(target, m, jobs)
    fill(target, m, b, jobs)
    fill(target, a, m, jobs)


def summarise(targets):
    rows = []
    for t in targets:
        for y in sorted(YEARS):
            if path(t, y).exists():
                f = pd.read_excel(path(t, y), usecols=["feasible", "decided"])
                rows.append({"year": y, "target": NAMES[t], "feasible": int((f.feasible == 1).sum()),
                             "combinations": len(f), "pct_feasible": 100 * (f.feasible == 1).mean(),
                             "solves": int((f.decided == "solved").sum())})
    by_year = pd.DataFrame(rows)
    first = []
    for t, s in by_year.groupby("target", sort=False):
        ok = s[s.feasible > 0]
        first.append({"target": t, "first_feasible_year": int(ok.year.min()) if len(ok) else None,
                      "pct_in_first_year": ok.pct_feasible.iloc[0] if len(ok) else 0.0,
                      "pct_2050": s[s.year == 2050].pct_feasible.iloc[0] if (s.year == 2050).any() else None})
    first = pd.DataFrame(first)
    wide = by_year.pivot(index="year", columns="target", values="pct_feasible").round(2)
    with pd.ExcelWriter(OUT) as xw:
        wide.reset_index().to_excel(xw, sheet_name="by_year", index=False)
        first.to_excel(xw, sheet_name="first_year", index=False)
        by_year.to_excel(xw, sheet_name="detail", index=False)
    print(wide.to_string())
    print(first.to_string(index=False))
    print(f"written: {OUT}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--targets", nargs="+", default=["both", "bof", "dri"], choices=list(NAMES))
    args = p.parse_args()
    RESULTS.mkdir(exist_ok=True)
    keep_awake()
    try:
        for t in args.targets:
            for y in ANCHORS:                       # 2050, 2045, ..., 2025, each carried from the next
                ensure(t, y, args.jobs)
            for b, a in zip(ANCHORS, ANCHORS[1:]):  # then the years in each 5-year gap
                fill(t, a, b, args.jobs)
        summarise(args.targets)
    finally:
        keep_awake(False)
    return 0


if __name__ == "__main__":
    rc = main()
    pause_if_double_clicked()
    raise SystemExit(rc)
