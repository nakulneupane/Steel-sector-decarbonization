#!/usr/bin/env python3
"""Reads: ../../Model/model.mod, ../Structural/Feasibility drivers (supply/*.mod, template), cbam_constraints.mod
Writes: results/cbam_<target>_<year>.xlsx (sheet cells)
"""
import argparse
import itertools
import multiprocessing as mp
import pathlib
import random
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent                                          # Analyses/
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Structural" / "Feasibility drivers"))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402
import run_feasibility_drivers as sweep                       # noqa: E402

CONSTRAINTS = HERE / "cbam_constraints.mod"
THETA_GRID = 0.5
CCS_FIXED = 0.25                                            # before 2035: no effect, held fixed

# Levers, each listed from least to most favourable: (name, [(label, model value), ...])
LEVERS = [
    ("ccoal", [("scarce", "ccoal_scarce"), ("midlow", "ccoal_midlow"), ("midhigh", "ccoal_midhigh"),
               ("abundant", "ccoal_abundant")]),
    ("ng", [("scarce", "ng_bau"), ("midlow", "ng_midlow"), ("midhigh", "ng_midhigh"), ("abundant", "ng_policy")]),
    ("h2_start", [(y, y) for y in (2045, 2040, 2035, 2030)]),
    ("scrap_rate", [(r, r) for r in (0.04, 0.05, 0.06, 0.07)]),
    ("ramp", [("low", 1_000_000), ("medium", 2_000_000), ("high", 3_000_000)]),
    ("build_cap", [("tight", 20e6), ("mid", 30e6)]),
    ("legacy", [("mandated-phaseout", 1), ("run-life", 0)]),
    ("ccs_phi", [(p, p) for p in (0.0, 0.05, 0.10, 0.25)]),
]
MODEL_PARAM = {"h2_start": "ng_h2_start_year", "scrap_rate": "n8_scrap_rate", "ramp": "h2_ref_cap",
               "build_cap": "cap_add_common", "legacy": "legacy_phaseout", "ccs_phi": "phi_2050"}
ROUTES = [("bof", "steel_bof"), ("cdri", "coaldri_output"), ("ngdri", "ngdri_output"),
          ("h2dri", "h2dri_output"), ("scrap", "steel_scrap_eaf")]


def levers_for(year):
    """Levers varied in this test year (the CCS ceiling only from 2035)."""
    return [lv for lv in LEVERS if lv[0] != "ccs_phi" or year >= 2035]


# --- Solving ---
TARGETS = {"both": 0, "bof": 1, "dri": 2}                  # which benchmarks apply (cbam_check)


def solve(ampl, levels, year, target="both"):
    """levels: {lever: (label, value)}. Returns a result dict."""
    ampl.eval("include Model/model.mod;")
    ampl.read(str(sweep.SUPPLY / f"{levels['ccoal'][1]}.mod"))
    ampl.read(str(sweep.SUPPLY / f"{levels['ng'][1]}.mod"))
    ampl.read(str(sweep.TEMPLATE))
    ampl.read(str(CONSTRAINTS))
    ampl.eval(f"let theta_grid := {THETA_GRID}; let cbam_year := {year}; let cbam_check := {TARGETS[target]};")
    if "ccs_phi" not in levels:
        ampl.eval(f"let phi_2050 := {CCS_FIXED};")
    for k, (_, v) in levels.items():
        if k in MODEL_PARAM:
            ampl.eval(f"let {MODEL_PARAM[k]} := {v};")
    try:
        ampl.eval("option solver gurobi; option gurobi_options 'Threads=1'; solve;")
        status = ampl.get_value("solve_result")
    except Exception as exc:                 # AMPL presolve can prove infeasibility before Gurobi runs
        if "cannot hold" not in str(exc):
            raise
        status = "infeasible"
    res = {"status": status}
    if status == "solved":
        res["objective"] = ampl.get_objective("obj").value()
        total = ampl.get_value(f"total_steel[{year}]")
        for r, var in ROUTES:
            out = ampl.get_value(f"{var}[{year}]")
            res[f"share_{r}"] = out / total if total else 0
            if r != "scrap":
                res[f"int_{r}"] = ampl.get_value(f'cb_d["{r}"]') / out if out > 1e3 else np.nan
    return res


def _close():
    if getattr(_worker, "ampl", None) is not None:
        try:
            _worker.ampl.close()
        except Exception:
            pass
        _worker.ampl = None


def _init():
    _worker.ampl = None
    mp.util.Finalize(None, _close, exitpriority=10)


def _worker(job):
    idx, levels, year, target = job
    for attempt in range(3):                # retry transient failures (e.g. licence check)
        try:
            if _worker.ampl is None:
                time.sleep(random.uniform(0, 3))
                _worker.ampl = sweep.new_ampl()
            return idx, solve(_worker.ampl, levels, year, target)
        except Exception as exc:
            _close()
            err = exc
            time.sleep(2)
    return idx, {"status": f"ERROR: {type(err).__name__}: {err}"[:200]}


# --- Pruning ---
def run(args):
    import pandas as pd
    year = args.year
    levers = levers_for(year)
    grid = np.array(list(itertools.product(*(range(len(v)) for _, v in levers))))   # level index, 0 = worst
    n = len(grid)
    state = np.full(n, -1)                  # -1 undecided, 0 infeasible, 1 feasible
    how = np.array([""] * n, dtype=object)
    results = {}
    print(f"test year {year}: {n:,} combinations, {len(levers)} levers", flush=True)

    def levels_of(i):
        return {name: vals[grid[i][k]] for k, (name, vals) in enumerate(levers)}

    def propagate(i, feasible):
        if feasible:                        # everything at least as favourable is feasible
            mask = (grid >= grid[i]).all(axis=1) & (state == -1)
            state[mask] = 1
        else:                               # everything at most as favourable is infeasible
            mask = (grid <= grid[i]).all(axis=1) & (state == -1)
            state[mask] = 0
        how[mask] = "implied"

    best, worst = n - 1, 0                  # itertools.product puts all-best last, all-worst first
    rank = grid.sum(axis=1) / grid.max(axis=0).sum()
    batch = [best, worst]
    if args.carry_from:                     # infeasible in a later test year -> assumed infeasible here
        later = pd.read_excel(out_path(args.target, args.carry_from))
        names = [name for name, _ in levers]
        if "ccs_phi" not in names:          # CCS has no effect this year: feasible here means feasible
            later = later[pd.to_numeric(later.ccs_phi) == 0]   # later at every CCS level, incl. none
        def norm(v):                        # 0 / 0.0 / "0.0" all compare equal
            try:
                return f"{float(v):g}"
            except (TypeError, ValueError):
                return str(v)
        bad = {tuple(norm(v) for v in r) for r in later.loc[later.feasible == 0, names].itertuples(index=False)}
        keys = [tuple(norm(lab) for lab, _ in levels_of(i).values()) for i in range(n)]
        carried = np.array([k in bad for k in keys])
        state[carried], how[carried] = 0, f"carried from {args.carry_from}"
        rng = np.random.default_rng(0)      # check the assumption on a random sample
        check = list(rng.choice(np.flatnonzero(carried), size=min(args.check, int(carried.sum())), replace=False))
        batch = [best, worst] + check
        print(f"carried {int(carried.sum()):,} infeasible from {args.carry_from}; "
              f"checking {len(check)} of them by solving", flush=True)
    pool = mp.Pool(args.jobs, initializer=_init)
    t0, solved, carry_broken = time.time(), 0, False
    try:
        while batch:
            jobs = [(i, levels_of(i), year, args.target) for i in batch]
            for i, res in pool.imap_unordered(_worker, jobs):
                if res["status"].startswith("ERROR"):
                    raise SystemExit(f"solve failed for {levels_of(i)}: {res['status']}")
                solved += 1
                feasible = res["status"] == "solved"
                results[i] = res
                if state[i] not in (-1, int(feasible)):   # pruning assumes monotone levers and years
                    print(f"  WARNING: {levels_of(i)} solved {'feasible' if feasible else 'infeasible'} "
                          f"but was {how[i]} otherwise", flush=True)
                    carry_broken |= str(how[i]).startswith("carried")
                state[i], how[i] = int(feasible), "solved"
                propagate(i, feasible)
            if carry_broken:
                print("carry-over assumption failed for this year; run it again without --carry-from")
                return 3
            undecided = np.flatnonzero(state == -1)
            print(f"  solved {solved:,}  feasible {int((state == 1).sum()):,}  infeasible {int((state == 0).sum()):,}"
                  f"  undecided {len(undecided):,}  ({(time.time() - t0) / 60:.1f} min)", flush=True)
            if not len(undecided):
                break
            # next batch: undecided combinations nearest the middle of the undecided range,
            # spread out so one batch does not decide itself
            mid = np.median(rank[undecided])
            order = undecided[np.argsort(np.abs(rank[undecided] - mid), kind="stable")]
            rng = np.random.default_rng(solved)
            take = order[: max(args.jobs * 4, 1)]
            batch = list(rng.permutation(take)[: args.jobs * 2])
    finally:
        pool.close()
        pool.join()

    rows = []
    ccs_levels = [p for p, _ in dict(LEVERS)["ccs_phi"]]
    for i in range(n):
        lv = levels_of(i)
        row = {name: lab for name, (lab, _) in lv.items()}
        row.update({"target": args.target, "test_year": year, "theta_grid": THETA_GRID,
                    "feasible": int(state[i]), "decided": how[i]})
        row.update({k: v for k, v in results.get(i, {}).items() if k != "status"})
        if "ccs_phi" in row:
            rows.append(row)
        else:                               # before 2035 the CCS ceiling has no effect: same result at every level
            rows += [{**row, "ccs_phi": p} for p in ccs_levels]
    df = pd.DataFrame(rows)
    out = out_path(args.target, year)
    tmp = out.with_suffix(".tmp.xlsx")                  # write then rename, so a stopped run
    df.to_excel(tmp, sheet_name="cells", index=False)   # never leaves a half-written file
    tmp.replace(out)
    print(f"done: {solved:,} solves for {n:,} combinations in {(time.time() - t0) / 60:.1f} min; "
          f"feasible {int((state == 1).sum()):,} ({100 * (state == 1).mean():.1f} %)")
    print(f"written: {out}")
    return 0


def out_path(target, year):
    return HERE / "results" / f"cbam_{target}_{year}.xlsx"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--year", type=int, required=True, help="test year (2030, 2035, ...)")
    p.add_argument("--target", choices=list(TARGETS), default="both",
                   help="benchmarks that apply: both, bof (BF-BOF only), dri (DRI-EAF only)")
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--carry-from", type=int, metavar="YEAR",
                   help="treat combinations infeasible in this later test year as infeasible")
    p.add_argument("--check", type=int, default=40, help="carried combinations re-solved as a check")
    args = p.parse_args()
    keep_awake()
    try:
        return run(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    rc = main()
    pause_if_double_clicked()
    raise SystemExit(rc)
