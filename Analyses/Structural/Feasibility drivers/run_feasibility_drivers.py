#!/usr/bin/env python3
"""Reads: ../../../Model/model.mod, template_feasibility_drivers.mod, supply/*.mod, report.mod
Writes: feasibility_drivers.xlsx (sheets raw_matrix, sobol_by_ef)
"""
import argparse
import csv
import itertools
import multiprocessing as mp
import pathlib
import random
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]                                  # Analyses/: shared helpers; the model (Model/) is in its parent folder
sys.path.insert(0, str(ROOT))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402
SUPPLY = HERE / "supply"
TEMPLATE = HERE / "template_feasibility_drivers.mod"
REPORT = HERE / "report.mod"
OUT = HERE / "feasibility_drivers.xlsx"
PROGRESS = HERE / "feasibility_drivers_progress.csv"    # working file; removed when the xlsx is written

# --- Levers ---
# (label, value). Supply levels are (label, trajectory file in supply/).
CCOAL = [                                   # coking-coal availability, 2050 cap
    ("abundant", "ccoal_abundant"),         # 293.6 Mt
    ("midhigh",  "ccoal_midhigh"),          # 230.0 Mt
    ("midlow",   "ccoal_midlow"),           # 166.5 Mt
    ("scarce",   "ccoal_scarce"),           # 102.9 Mt
]
NG = [                                      # natural gas for steel, 2050 cap
    ("abundant", "ng_policy"),              # 22.5 Mt
    ("midhigh",  "ng_midhigh"),             # 17.5 Mt
    ("midlow",   "ng_midlow"),              # 12.5 Mt
    ("scarce",   "ng_bau"),                 # 7.5 Mt
]
H2_START = [2030, 2035, 2040, 2045]         # first year H2-DRI may operate
SCRAP_RATE = [0.04, 0.05, 0.06, 0.07]       # growth of scrap availability, 1/yr
THETA_GRID = [0.25, 0.5, 0.75]              # grid learning: share of the way to a zero-carbon grid by 2050
RAMP = [("low", 1_000_000),                 # electrolyser ramp scale, t H2; peak additions = 0.25 x scale
        ("medium", 2_000_000),              # (0.25 / 0.5 / 0.75 Mt H2 per yr)
        ("high", 3_000_000)]
BUILD_CAP = [("tight", 20e6), ("mid", 30e6)]  # shared annual limit on new capacity, t/yr
LEGACY = [("run-life", 0),                  # 2025 fleet may run to the end of its life
          ("mandated-phaseout", 1)]         # 2025 fleet capped by a linear decline to zero in 2050
CCS_PHI = [0.0, 0.05, 0.10, 0.25]           # CCS deployment ceiling in 2050, share of capturable CO2
AVG_EMI = [1.6, 1.8, 2.0]                   # emission target: average tCO2/tCS over 2025-2050 (not a lever)

AXES = {"ccoal": CCOAL, "ng": NG, "h2_start": H2_START, "scrap_rate": SCRAP_RATE,
        "theta_grid": THETA_GRID, "ramp": RAMP, "build_cap": BUILD_CAP, "legacy": LEGACY,
        "ccs_phi": CCS_PHI, "avg_emi": AVG_EMI}

# Sobol drivers: raw_matrix column -> name used in sobol_by_ef
SOBOL_NICE = {
    "build_cap": "Build budget", "scrap_rate": "Scrap growth", "h2_start": "H2 start year",
    "ccoal": "Coking-coal supply", "theta_grid_target": "Grid learning", "ramp": "H2 supply ramp",
    "legacy": "Legacy retirement", "ng": "NG supply", "ccs_phi": "CCS deployment",
}
SOBOL_AXES = list(SOBOL_NICE)

# --- Output columns ---
COORDS = ["ccoal", "ng", "h2_start", "scrap_rate", "theta_grid_target",
          "ramp", "build_cap", "legacy", "ccs_phi", "avg_emi"]
STATUS = ["solve_result", "objective", "theta_grid"]
METRICS = [
    ("grid_ef_2050", "n9_grid_ef[2050]"), ("tariff_2050", "ng_cost_power[2050]"),
    ("lcop", "m_lcop"), ("emis2050", "total_emissions[2050]/total_steel[2050]"),
    ("cum_co2", "m_cum_co2"), ("avg_emis", "m_avg_emis"),
    ("share_bof", "m_sh_bof"), ("share_cdri", "m_sh_cdri"), ("share_ngdri", "m_sh_ngdri"),
    ("share_h2", "m_sh_h2"), ("share_scrap", "m_sh_scrap"), ("ccs_2050", "total_ccs[2050]"),
    ("cum_ccoal_import", "m_cum_ccoal_import"), ("cum_ng_import", "m_cum_ng_import"),
    ("cum_ccoal_bill", "m_cum_ccoal_bill"), ("cum_ng_bill", "m_cum_ng_bill"),
]
COLUMNS = COORDS + STATUS + [c for c, _ in METRICS]


def cells():
    names = list(AXES)
    for combo in itertools.product(*(AXES[n] for n in names)):
        yield dict(zip(names, combo))


def coord_key(cell):
    return (cell["ccoal"][0], cell["ng"][0], cell["h2_start"], cell["scrap_rate"],
            cell["theta_grid"], cell["ramp"][0], cell["build_cap"][0], cell["legacy"][0],
            cell["ccs_phi"], cell["avg_emi"])


def row_key(r):
    return (r["ccoal"], r["ng"], int(r["h2_start"]), float(r["scrap_rate"]),
            float(r["theta_grid_target"]), r["ramp"], r["build_cap"], r["legacy"],
            float(r["ccs_phi"]), float(r["avg_emi"]))


# --- Solving ---
def new_ampl():
    from amplpy import AMPL

    ampl = AMPL()
    ampl.cd(str(ROOT.parent))
    ampl.set_option("solver_msg", 0)
    try:
        ampl.set_option("TMPDIR", tempfile.mkdtemp(prefix="amplfd_"))
    except Exception:
        pass
    return ampl


def solve_cell(cell, solver="gurobi", ampl=None):
    """Solve one cell."""
    own = ampl is None
    if own:
        ampl = new_ampl()
    ampl.eval("include Model/model.mod;")
    ampl.read(str(SUPPLY / f"{cell['ccoal'][1]}.mod"))
    ampl.read(str(SUPPLY / f"{cell['ng'][1]}.mod"))
    ampl.read(str(TEMPLATE))
    ampl.eval(f"let ng_h2_start_year := {cell['h2_start']};")
    ampl.eval(f"let avg_emi := {cell['avg_emi']};")
    ampl.eval(f"let h2_ref_cap := {cell['ramp'][1]};")
    ampl.eval(f"let n8_scrap_rate := {cell['scrap_rate']};")
    ampl.eval(f"let legacy_phaseout := {cell['legacy'][1]};")
    ampl.eval(f"let cap_add_common := {cell['build_cap'][1]};")
    ampl.eval(f"let theta_grid := {cell['theta_grid']};")
    ampl.eval(f"let phi_2050 := {cell['ccs_phi']};")
    ampl.eval(f"option solver {solver};")
    if solver == "gurobi":
        ampl.eval("option gurobi_options 'Threads=1';")
    ampl.eval("solve;")

    status = ampl.get_value("solve_result")
    row = {"ccoal": cell["ccoal"][0], "ng": cell["ng"][0], "h2_start": cell["h2_start"],
           "scrap_rate": cell["scrap_rate"], "theta_grid_target": cell["theta_grid"],
           "ramp": cell["ramp"][0], "build_cap": cell["build_cap"][0],
           "legacy": cell["legacy"][0], "ccs_phi": cell["ccs_phi"], "avg_emi": cell["avg_emi"],
           "solve_result": status, "objective": "", "theta_grid": ampl.get_value("theta_grid")}
    row.update({col: "" for col, _ in METRICS})
    if status == "solved":                 # objective and metrics are meaningful only for feasible cells
        row["objective"] = ampl.get_objective("obj").value()
        ampl.read(str(REPORT))
        for col, expr in METRICS:
            row[col] = ampl.get_value(expr)
    if own:
        ampl.close()
    return row


def _close_worker_ampl():
    if getattr(_worker, "ampl", None) is not None:
        try:
            _worker.ampl.close()
        except Exception:
            pass
        _worker.ampl = None


def _init(solver):
    _worker.solver = solver
    _worker.ampl = None
    # Close this worker's AMPL process when the worker exits
    mp.util.Finalize(None, _close_worker_ampl, exitpriority=10)


def _worker(cell):
    try:
        if _worker.ampl is None:
            _worker.ampl = new_ampl()
        return solve_cell(cell, solver=_worker.solver, ampl=_worker.ampl)
    except Exception as exc:
        try:                                # replace a failed instance for the next cell
            _worker.ampl.close()
        except Exception:
            pass
        _worker.ampl = None
        row = {c: "" for c in COLUMNS}
        row.update({"ccoal": cell["ccoal"][0], "ng": cell["ng"][0], "h2_start": cell["h2_start"],
                    "scrap_rate": cell["scrap_rate"], "theta_grid_target": cell["theta_grid"],
                    "ramp": cell["ramp"][0], "build_cap": cell["build_cap"][0],
                    "legacy": cell["legacy"][0], "ccs_phi": cell["ccs_phi"],
                    "avg_emi": cell["avg_emi"],
                    "solve_result": f"ERROR: {type(exc).__name__}: {exc}"[:200]})
        return row


# --- Sobol index ---
def compute_sobol(df):
    """Total Sobol index of each lever, per emission target."""
    import pandas as pd

    df = df[df.solve_result.astype(str) != ""].copy()
    df["y"] = (df.solve_result == "solved").astype(float)
    rows = []
    for ef in AVG_EMI:
        sub = df[df.avg_emi == ef]
        V, mu = sub["y"].var(ddof=0), sub["y"].mean()
        for a in SOBOL_AXES:
            cond = sub.groupby([x for x in SOBOL_AXES if x != a])["y"].mean()
            rows.append({"avg_emi": ef, "driver": SOBOL_NICE[a],
                         "S_T": round(1 - ((cond - mu) ** 2).mean() / V, 4)})
    return pd.DataFrame(rows)


# --- Runs ---
def run(args):
    if args.fresh:
        PROGRESS.unlink(missing_ok=True)
    elif OUT.exists() and not PROGRESS.exists():
        print(f"already done: {OUT.name} exists. Use --fresh to solve everything again.")
        return 0
    todo = list(cells())
    done = set()
    if PROGRESS.exists():                              # continue an interrupted run
        with open(PROGRESS, newline="") as fh:
            kept = [r for r in csv.DictReader(fh) if not r["solve_result"].startswith("ERROR")]
        with open(PROGRESS, "w", newline="") as fh:    # failed cells are dropped and solved again
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(kept)
        done = {row_key(r) for r in kept}
        todo = [c for c in todo if coord_key(c) not in done]
        print(f"resume: {len(done):,} done, {len(todo):,} remaining")
    mode = "a" if done else "w"
    t0, n = time.time(), {"solved": 0, "infeasible": 0, "error": 0}

    with open(PROGRESS, mode, newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        if mode == "w":
            w.writeheader()
        pool = mp.Pool(args.jobs, initializer=_init, initargs=(args.solver,))
        try:
            for i, row in enumerate(pool.imap_unordered(_worker, todo, chunksize=8), 1):
                w.writerow(row)
                sr = str(row["solve_result"])
                n["solved" if sr == "solved" else "error" if sr.startswith("ERROR") else "infeasible"] += 1
                if i % 1000 == 0 or i == len(todo):
                    fh.flush()
                    rate = i / (time.time() - t0)
                    print(f"  {i:>7,}/{len(todo):,}  {rate:5.1f} cell/s  "
                          f"ETA {(len(todo) - i) / rate / 60:6.1f} min  {n}", flush=True)
        finally:
            pool.close()                       # graceful exit: workers run their finalizers and
            pool.join()                        # close their AMPL processes
    print(f"done in {(time.time() - t0) / 60:.1f} min: {n}")
    if n["error"]:
        print(f"{n['error']} cells failed; run again to retry them. xlsx not written.")
        return 1

    import pandas as pd
    raw = pd.read_csv(PROGRESS)
    assert len(raw) == len(list(cells())), "progress file incomplete; run again to finish it"
    with pd.ExcelWriter(OUT) as xw:
        raw.to_excel(xw, sheet_name="raw_matrix", index=False)
        compute_sobol(raw).to_excel(xw, sheet_name="sobol_by_ef", index=False)
    PROGRESS.unlink()
    print(f"written: {OUT}")
    return 0


def check(args):
    """Re-solve a few random cells and compare with the stored xlsx (validation)."""
    import pandas as pd

    stored = pd.read_excel(OUT, sheet_name="raw_matrix")
    stored = {row_key(r): r for r in stored.to_dict("records")}
    picks = random.Random(args.seed).sample(list(cells()), args.check)
    ampl, ok = new_ampl(), True
    for c in picks:
        new = solve_cell(c, solver=args.solver, ampl=ampl)
        old = stored[coord_key(c)]
        solved = new["solve_result"] == "solved"
        same = new["solve_result"] == old["solve_result"] and (
            not solved or abs(new["objective"] - old["objective"]) <= 1e-6 * abs(old["objective"]))
        ok &= same
        obj = f"  obj {new['objective']:.6g} vs {old['objective']:.6g}" if solved else ""
        print(f"{'OK  ' if same else 'DIFF'} {coord_key(c)}  {new['solve_result']:>10}{obj}")
    ampl.close()
    print("all match" if ok else "MISMATCH")
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--solver", default="gurobi")
    p.add_argument("--fresh", action="store_true", help="discard earlier results and solve everything again")
    p.add_argument("--check", type=int, metavar="N", help="re-solve N random cells and compare")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    if args.check:
        return check(args)
    keep_awake()
    try:
        return run(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    rc = main()
    pause_if_double_clicked()
    raise SystemExit(rc)
