#!/usr/bin/env python3
"""Reads: ../../Model/model.mod, ../Structural/Feasibility drivers (feasibility_drivers.xlsx, supply/*.mod, report.mod), template_monte_carlo.mod
Writes: monte_carlo.xlsx (sheets ef1.8, plot_violin)
"""
import argparse
import csv
import multiprocessing as mp
import pathlib
import random
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent                                          # Analyses/: shared helpers; the model (Model/) is in its parent folder
sys.path.insert(0, str(ROOT))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402
FD = ROOT / "Structural" / "Feasibility drivers"
FEAS_XLSX = FD / "feasibility_drivers.xlsx"
SUPPLY = FD / "supply"
REPORT = FD / "report.mod"
TEMPLATE = HERE / "template_monte_carlo.mod"
OUT = HERE / "monte_carlo.xlsx"
PROGRESS = HERE / "monte_carlo_progress.csv"                # working file; removed when the xlsx is written

# --- Settings ---
TARGETS = [1.6, 1.8, 2.0]        # emission targets, tCO2/tCS
CCS_LEVELS = [0.25]              # CCS deployment ceilings (phi_2050) to include; None = all four
N_DRAWS = 60                     # worlds per pathway
DRAW_SEED = 20260824


def _grid(lo, hi, step):
    n = int(round((hi - lo) / step))
    return [round(lo + i * step, 6) for i in range(n + 1)]


# The five uncertain inputs and the values each world can take (prices constant over time)
INPUTS = {
    "ccoal_price": _grid(150, 300, 10),   # coking coal, $/t (central 200)
    "ng_price": _grid(5, 20, 1),          # natural gas, $/MMBtu GCV (central 12)
    "scrap_price": _grid(300, 500, 10),   # steel scrap, $/t (central 400)
    "theta_tech": _grid(0, 1, 0.1),       # electrolyser and renewable learning
    "theta_ccs": _grid(0, 1, 0.1),        # CCS capital and transport-and-storage cost learning
}

# Lever levels as stored in the feasibility workbook -> model values
SUPPLY_FILE = {
    "ccoal": {"abundant": "ccoal_abundant", "midhigh": "ccoal_midhigh",
              "midlow": "ccoal_midlow", "scarce": "ccoal_scarce"},
    "ng": {"abundant": "ng_policy", "midhigh": "ng_midhigh", "midlow": "ng_midlow", "scarce": "ng_bau"},
}
RAMP = {"low": 1_000_000, "medium": 2_000_000, "high": 3_000_000}   # electrolyser ramp scale, t H2
BUILD_CAP = {"tight": 20_000_000, "mid": 30_000_000}               # annual build limit, t/yr
LEGACY = {"run-life": 0, "mandated-phaseout": 1}

LEVERS = ["ccoal", "ng", "h2_start", "scrap_rate", "theta_grid_target",
          "ramp", "build_cap", "legacy", "ccs_phi", "avg_emi"]
METRICS = [                                                  # recorded for solved rows
    ("lcop", "m_lcop"),                                      # levelised cost of production, $/tCS
    ("share_bof", "m_sh_bof"), ("share_cdri", "m_sh_cdri"), ("share_ngdri", "m_sh_ngdri"),
    ("share_h2", "m_sh_h2"), ("share_scrap", "m_sh_scrap"),  # 2050 route shares
    ("emis2050", "total_emissions[2050]/total_steel[2050]"),  # 2050 emission intensity, tCO2/tCS
    ("cum_co2", "m_cum_co2"),                                # cumulative CO2 2025-2050, t
    ("cum_captured", "sum{t in T} total_ccs[t]"),            # cumulative CO2 captured, t
]
COLUMNS = ["cell_id", "draw_id"] + LEVERS + list(INPUTS) + ["solve_result"] + [c for c, _ in METRICS]


def sample_draws(n=N_DRAWS, seed=DRAW_SEED):
    """Balanced, seeded draws of the five inputs."""
    rng = random.Random(seed)
    cols = {}
    for k, levels in INPUTS.items():
        q, r = divmod(n, len(levels))
        col = levels * q + rng.sample(levels, r)
        rng.shuffle(col)
        cols[k] = col
    return [{"draw_id": i, **{k: cols[k][i] for k in INPUTS}} for i in range(n)]


def feasible_cells():
    """Feasible cells of the feasibility sweep at the selected targets and CCS levels."""
    import pandas as pd
    df = pd.read_excel(FEAS_XLSX, sheet_name="raw_matrix", usecols=LEVERS + ["solve_result"])
    df = df[(df.solve_result == "solved") & df.avg_emi.isin(TARGETS)]
    if CCS_LEVELS is not None:
        df = df[df.ccs_phi.isin(CCS_LEVELS)]
    df = df[LEVERS].reset_index(drop=True)
    df.insert(0, "cell_id", df.index)
    return df.to_dict("records")


# --- Solving ---
def new_ampl():
    from amplpy import AMPL

    ampl = AMPL()
    ampl.cd(str(ROOT.parent))
    ampl.set_option("solver_msg", 0)
    try:
        ampl.set_option("TMPDIR", tempfile.mkdtemp(prefix="amplmc_"))
    except Exception:
        pass
    return ampl


def solve(cell, draw, solver="gurobi", ampl=None):
    """Solve one pathway in one world."""
    own = ampl is None
    if own:
        ampl = new_ampl()
    ampl.eval("include Model/model.mod;")
    ampl.read(str(SUPPLY / f"{SUPPLY_FILE['ccoal'][cell['ccoal']]}.mod"))
    ampl.read(str(SUPPLY / f"{SUPPLY_FILE['ng'][cell['ng']]}.mod"))
    ampl.read(str(TEMPLATE))
    ampl.eval(f"let ng_h2_start_year := {int(cell['h2_start'])};")
    ampl.eval(f"let avg_emi := {cell['avg_emi']};")
    ampl.eval(f"let h2_ref_cap := {RAMP[cell['ramp']]};")
    ampl.eval(f"let n8_scrap_rate := {cell['scrap_rate']};")
    ampl.eval(f"let legacy_phaseout := {LEGACY[cell['legacy']]};")
    ampl.eval(f"let cap_add_common := {BUILD_CAP[cell['build_cap']]};")
    ampl.eval(f"let theta_grid := {cell['theta_grid_target']};")
    ampl.eval(f"let phi_2050 := {cell['ccs_phi']};")
    ampl.eval(f"let ng_cost_ccoal := {draw['ccoal_price']};")
    ampl.eval(f"let {{t in T}} n5_cost_NG[t] := {draw['ng_price']};")
    ampl.eval(f"let ng_cost_scrap := {draw['scrap_price']};")
    ampl.eval(f"let theta_tech := {draw['theta_tech']};")
    ampl.eval(f"let theta_ccs := {draw['theta_ccs']};")
    ampl.eval(f"option solver {solver};")
    if solver == "gurobi":
        ampl.eval("option gurobi_options 'Threads=1';")
    ampl.eval("solve;")

    status = ampl.get_value("solve_result")
    row = {**cell, **{k: draw[k] for k in ["draw_id", *INPUTS]}, "solve_result": status}
    row.update({c: "" for c, _ in METRICS})
    if status == "solved":
        ampl.read(str(REPORT))
        for c, expr in METRICS:
            row[c] = ampl.get_value(expr)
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
    # close this worker's AMPL process when the worker exits
    mp.util.Finalize(None, _close_worker_ampl, exitpriority=10)


def _worker(job):
    cell, draw = job
    for attempt in range(3):               # retry transient failures (e.g. AMPL licence check at start-up)
        try:
            if _worker.ampl is None:
                time.sleep(random.uniform(0, 5))   # stagger AMPL start-ups across workers
                _worker.ampl = new_ampl()
            return solve(cell, draw, solver=_worker.solver, ampl=_worker.ampl)
        except Exception as exc:
            _close_worker_ampl()           # replace the failed instance and try again
            err = exc
            time.sleep(2)
    row = {**cell, **{k: draw[k] for k in ["draw_id", *INPUTS]}}
    row.update({c: "" for c, _ in METRICS})
    row["solve_result"] = f"ERROR: {type(err).__name__}: {err}"[:200]
    return row


# --- Runs ---
def run(args):
    if args.fresh:
        PROGRESS.unlink(missing_ok=True)
    elif OUT.exists() and not PROGRESS.exists():
        print(f"already done: {OUT.name} exists. Use --fresh to solve everything again.")
        return 0
    draws = sample_draws(args.draws)
    cells = feasible_cells()
    jobs = [(c, d) for c in cells for d in draws]
    print(f"{len(cells):,} feasible pathways x {len(draws)} worlds = {len(jobs):,} solves "
          f"(targets {TARGETS}, CCS levels {CCS_LEVELS})", flush=True)

    done = set()
    if PROGRESS.exists():                              # continue an interrupted run
        with open(PROGRESS, newline="") as fh:
            kept = [r for r in csv.DictReader(fh) if not r["solve_result"].startswith("ERROR")]
        with open(PROGRESS, "w", newline="") as fh:      # failed rows are dropped and solved again
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(kept)
        done = {(int(r["cell_id"]), int(r["draw_id"])) for r in kept}
        jobs = [(c, d) for c, d in jobs if (c["cell_id"], d["draw_id"]) not in done]
        print(f"resume: {len(done):,} done, {len(jobs):,} remaining", flush=True)
    mode = "a" if done else "w"
    t0, n = time.time(), {"solved": 0, "infeasible": 0, "error": 0}

    with open(PROGRESS, mode, newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        if mode == "w":
            w.writeheader()
        pool = mp.Pool(args.jobs, initializer=_init, initargs=(args.solver,))
        try:
            for i, row in enumerate(pool.imap_unordered(_worker, jobs, chunksize=8), 1):
                w.writerow(row)
                sr = str(row["solve_result"])
                n["solved" if sr == "solved" else "error" if sr.startswith("ERROR") else "infeasible"] += 1
                if i % 2000 == 0 or i == len(jobs):
                    fh.flush()
                    rate = i / (time.time() - t0)
                    print(f"  {i:>8,}/{len(jobs):,}  {rate:5.1f}/s  "
                          f"ETA {(len(jobs) - i) / rate / 3600:5.1f} h  {n}", flush=True)
        finally:
            pool.close()                   # graceful exit: workers close their AMPL processes
            pool.join()
    print(f"done in {(time.time() - t0) / 3600:.1f} h: {n}", flush=True)
    if n["error"]:
        print(f"{n['error']} solves failed; run again to retry them. xlsx not written.")
        return 1

    import pandas as pd
    df = pd.read_csv(PROGRESS)
    assert len(df) == len(cells) * len(draws), "progress file incomplete; run again to finish it"
    write_workbook(df)
    PROGRESS.unlink()
    return 0


def write_workbook(df):
    """Plot data: the solves of the PLOT_EF target (columns the uncertainty plot reads) and the violin data."""
    import pandas as pd
    df = df.sort_values(["avg_emi", "cell_id", "draw_id"])[COLUMNS]
    keep = {"cell_id", "draw_id", "solve_result", "lcop", *INPUTS, *(c for c, _ in ROUTES)}
    with pd.ExcelWriter(OUT) as xw:
        df[df.avg_emi == PLOT_EF][[c for c in COLUMNS if c in keep]].to_excel(xw, sheet_name=f"ef{PLOT_EF}", index=False)
        plot_violin_data(df).to_excel(xw, sheet_name="plot_violin", index=False)
    print(f"written: {OUT}")


# --- Plot data ---
PLOT_EF = 1.8                                       # target of the uncertainty-risk figure
ROUTES = [("share_scrap", "Scrap-EAF"), ("share_h2", "H2-DRI"), ("share_ngdri", "NG-DRI"),
          ("share_cdri", "Coal-DRI"), ("share_bof", "BF-BOF")]
VIOLIN_SLICE = {"ramp": "high", "scrap_rate": (0.06, 0.07)}   # H2 ramp and scrap growth of the violins
N_BINS = 24                                         # histogram bins of the violins (one grid for all)


def plot_violin_data(df):
    """Cost violin data."""
    import numpy as np
    import pandas as pd
    sl = lambda x: x[(x.ramp == VIOLIN_SLICE["ramp"]) & x.scrap_rate.isin(VIOLIN_SLICE["scrap_rate"])]
    pop = sl(df)
    feas = sl(pd.read_excel(FEAS_XLSX, sheet_name="raw_matrix", usecols=LEVERS + ["solve_result"]))
    if CCS_LEVELS is not None:
        feas = feas[feas.ccs_phi.isin(CCS_LEVELS)]
    lcop_edges = np.histogram_bin_edges(pop.lcop, bins=N_BINS)
    emis_edges = np.histogram_bin_edges(pop.emis2050, bins=N_BINS)
    rows = []
    for (ef, yr), f in feas.groupby(["avg_emi", "h2_start"]):
        g = pop[(pop.avg_emi == ef) & (pop.h2_start == yr)]
        key = {"avg_emi": ef, "h2_start": yr}
        rows.append({"part": "cell", **key, "feasible_pct": 100 * (f.solve_result == "solved").mean(),
                     "n": len(g)})
        for b in np.unique(np.digitize(g.lcop, lcop_edges[1:-1])):
            s = g[np.digitize(g.lcop, lcop_edges[1:-1]) == b]
            rows.append({"part": "lcop_bin", **key, "lo": lcop_edges[b], "hi": lcop_edges[b + 1],
                         "count": len(s), **{label: s[col].mean() for col, label in ROUTES}})
        for b in np.unique(np.digitize(g.emis2050, emis_edges[1:-1])):
            s = g[np.digitize(g.emis2050, emis_edges[1:-1]) == b]
            rows.append({"part": "emis_bin", **key, "lo": emis_edges[b], "hi": emis_edges[b + 1],
                         "count": len(s)})
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--draws", type=int, default=N_DRAWS, help="worlds per pathway")
    p.add_argument("--solver", default="gurobi")
    p.add_argument("--fresh", action="store_true", help="discard earlier results and solve everything again")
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
