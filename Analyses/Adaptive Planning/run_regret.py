#!/usr/bin/env python3
"""Reads: ../../Model/model.mod, ../Structural/Feasibility drivers/supply/*.mod, template_regret.mod
Writes: regret.xlsx (sheet solves)
"""
import argparse
import csv
import multiprocessing as mp
import multiprocessing.util
import pathlib
import random
import sys
import tempfile
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent                                          # Analyses/: shared helpers; the model (Model/) is in its parent folder
sys.path.insert(0, str(ROOT))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402
SUPPLY = ROOT / "Structural" / "Feasibility drivers" / "supply"
TEMPLATE = HERE / "template_regret.mod"
OUT = HERE / "regret.xlsx"
PROGRESS = HERE / "regret_progress.csv"                     # working file; removed when the xlsx is written

# --- Settings ---
C = 2030                                    # commitment year
CHECKPOINTS = [2030, 2035, 2040, 2045]      # review years
ARRIVAL_YEARS = list(range(2030, 2050))     # true hydrogen arrival years
N_PER_YEAR = 50                             # worlds per arrival year (1,000 worlds, 10,000 solves)
BASE_SEED = 20260821
END = 2051                                  # lock year meaning "whole horizon locked"
IMPORT_P = 20000                            # penalty on imported steel in the objective, $/t
IMPORT_REPORT = 760                         # imported steel price used for reported costs, $/t
EMIS_PEN = 5000                             # penalty on exceeding the carbon budget, $/tCO2


def _grid(lo, hi, step):
    n = int(round((hi - lo) / step))
    return [round(lo + i * step, 6) for i in range(n + 1)]


# Central belief behind the 2030 plan
BACKDROP = {"theta_tech": 0.5, "theta_grid": 0.5, "theta_ccs": 0.5, "scrap_rate": 0.05,
            "ccoal_price": 200, "ng_price": 12, "scrap_price": 400,
            "ccoal": "abundant", "ng": "abundant"}
# Uncertain inputs of each world (same ranges as the Monte Carlo)
WORLD_AXES = {
    "theta_tech": _grid(0, 1, 0.1),
    "theta_grid": [0.25, 0.5, 0.75],
    "theta_ccs": _grid(0, 1, 0.1),
    "scrap_rate": [0.04, 0.05, 0.06, 0.07],
    "ccoal_price": _grid(150, 300, 10),
    "ng_price": _grid(5, 20, 1),
    "scrap_price": _grid(300, 500, 10),
    "ccoal": ["scarce", "midlow", "midhigh", "abundant"],
    "ng": ["scarce", "midlow", "midhigh", "abundant"],
}
SUPPLY_FILE = {
    "ccoal": {k: f"ccoal_{k}" for k in ("scarce", "midlow", "midhigh", "abundant")},
    "ng": {"scarce": "ng_bau", "midlow": "ng_midlow", "midhigh": "ng_midhigh", "abundant": "ng_policy"},
}

BUILD_CLASSES = ["bof", "cdri", "ngdri", "h2dri", "scrap", "scrapchain", "coalchain", "ngchain",
                 "h2elec", "h2re", "ccs_bf", "ccs_cdri", "ccs_ngdri"]
FINANCIAL = ("h2elec", "h2re", "h2dri")     # committed H2 capacity is paid for even if it cannot be built yet
OCAPEX = {"bof": "ocapex_bof", "cdri": "ocapex_cdri", "ngdri": "ocapex_ngdri",
          "h2dri": "ocapex_h2dri[t]", "scrap": "ocapex_scrap", "scrapchain": "ocapex_scrapchain",
          "coalchain": "ocapex_coalchain", "ngchain": "ocapex_ngchain", "h2elec": "ocapex_h2elec[t]",
          "h2re": "ocapex_h2re[t]", "ccs_bf": "ocapex_ccs[t]*ccs_mult_bf",
          "ccs_cdri": "ocapex_ccs[t]*ccs_mult_cdri", "ccs_ngdri": "ocapex_ccs[t]*ccs_mult_ngdri"}
PEAK_USE = {"bof": "steel_bof[t] - legacy_bof[t]", "cdri": "coaldri_output[t] - legacy_cdri[t]",
            "ngdri": "ngdri_output[t] - legacy_ngdri[t]", "h2dri": "h2dri_output[t] - legacy_h2dri[t]",
            "scrap": "steel_scrap_eaf[t] - legacy_scrap[t]",
            "scrapchain": "bof_scrap_in[t] + eaf_scrap_in[t] + scrap_eaf_scrap_in[t]",
            "h2elec": "h2dri_h2_in[t] + bf_h2_in[t]", "ccs_bf": "ccs_bf[t]",
            "ccs_cdri": "ccs_cdri[t]", "ccs_ngdri": "ccs_ngdri[t]"}
STRANDED = {"str_conv_B": ("bof", "cdri", "ngdri", "scrap"), "str_h2dri_B": ("h2dri",),
            "str_h2supply_B": ("h2elec", "h2re"), "str_ccs_B": ("ccs_bf", "ccs_cdri", "ccs_ngdri"),
            "str_scrapchain_B": ("scrapchain",), "str_othchain_B": ("coalchain", "ngchain")}

STRANDED_PV = {k.replace("_B", "_pv_B"): v for k, v in STRANDED.items()}   # same, discounted to 2025
# Needed capacity = peak output / util_max; only capacity above that is stranded
STEEL_ROUTES = ("bof", "cdri", "ngdri", "h2dri", "scrap")
RESULT_FIELDS = ["status", "pv_cost_B", "lcop_pv", "slack_Mt", "import_Mt", "ccs_Mt",
                 "int_achieved", "committed_B", "stranded_B", *STRANDED,
                 "stranded_pv_B", "stranded_pv_per_t", *STRANDED_PV]
FIELDS = ["run_id", "kind", "n_reviews", "wid", "realized", "belief", "tstar",
          *WORLD_AXES, *RESULT_FIELDS, "solve_s"]


def worlds_for(year, n):
    """Worlds for one arrival year, seeded per year."""
    rng = np.random.default_rng(BASE_SEED + year)
    out = []
    for i in range(n):
        w = {k: rng.choice(v) for k, v in WORLD_AXES.items()}
        w = {k: (str(v) if k in ("ccoal", "ng") else float(v)) for k, v in w.items()}
        out.append((f"{year}_{i}", w))
    return out


def belief_at(t_k, R, prior, next_t):
    """Belief about the arrival year at review t_k."""
    if R <= t_k:
        return R
    return prior if next_t is None else max(prior, next_t)


# --- Solving ---
def model_text(world, h2ready, tstar, committed):
    """AMPL text for one solve."""
    L = ["include Model/model.mod;",
         (SUPPLY / f"{SUPPLY_FILE['ccoal'][world['ccoal']]}.mod").read_text(encoding="utf-8"),
         (SUPPLY / f"{SUPPLY_FILE['ng'][world['ng']]}.mod").read_text(encoding="utf-8"),
         TEMPLATE.read_text(encoding="utf-8"),
         f"let ng_h2_start_year := {int(h2ready)};",
         f"let theta_tech := {world['theta_tech']};", f"let theta_grid := {world['theta_grid']};",
         f"let theta_ccs := {world['theta_ccs']};", f"let n8_scrap_rate := {world['scrap_rate']};",
         f"let ng_cost_ccoal := {world['ccoal_price']};",
         f"let {{t in T}} n5_cost_NG[t] := {world['ng_price']};",
         f"let ng_cost_scrap := {world['scrap_price']};"]
    for c in BUILD_CLASSES:
        L.append(f"param committed_build_{c}{{T}} default 0;")
        L += [f"let committed_build_{c}[{y}] := {v:.6f};" for y, v in committed.get(c, {}).items() if v > 1e-9]
    for c in BUILD_CLASSES:                 # physical floors on committed builds
        if c not in FINANCIAL:
            L.append(f"s.t. commit_{c}{{t in T: t < {int(tstar)}}}: build_{c}[t] >= committed_build_{c}[t];")
    for c in FINANCIAL:                     # committed H2 capacity paid for even if not built
        L.append(f"var pay_{c}_extra{{T}} >= 0;")
        L.append(f"s.t. pay_{c}_def{{t in T: t < {int(tstar)}}}: "
                 f"pay_{c}_extra[t] >= committed_build_{c}[t] - build_{c}[t];")
    # The shared build limit applies only to years not yet locked
    L.append("drop cap_add_total;")
    L.append(f"s.t. cap_add_total_free{{t in T: t > first(T) and t >= {int(tstar)}}}: "
             "build_bof[t] + build_cdri[t] + build_ngdri[t] + build_scrap[t] + build_h2dri[t] "
             "<= (if h2_ramp_mode = 0 then H2_BIGM else cap_add_common);")
    L += [f"drop min_util_{c};" for c in ("bof", "cdri", "ngdri", "h2dri", "scrap")]
    L += ["var steel_import{T} >= 0;", "drop meet_demand;",
          "s.t. meet_demand_elastic{t in T}: total_steel[t] + steel_import[t] = dem[t];",
          "drop emission_monotonic;", "drop avg_emis_cap_total;", "var emis_slack >= 0;",
          "s.t. cap_elastic: sum{t in T} total_emissions[t] <= avg_emi * sum{t in T} dem[t] + emis_slack;",
          "minimize obj2: sum{t in T} discount_factor[t] * (total_cost[t]"
          " + ocapex_h2elec[t]*pay_h2elec_extra[t] + ocapex_h2re[t]*pay_h2re_extra[t]"
          f" + ocapex_h2dri[t]*pay_h2dri_extra[t] + {IMPORT_P}*steel_import[t]) + {EMIS_PEN}*emis_slack;",
          "objective obj2;", "option solver gurobi;",
          "option gurobi_options 'Threads=1 TimeLimit=300';", "solve;"]
    return "\n".join(L)


def new_ampl():
    from amplpy import AMPL
    ampl = AMPL()
    ampl.cd(str(ROOT.parent))
    ampl.set_option("solver_msg", 0)
    try:
        ampl.set_option("TMPDIR", tempfile.mkdtemp(prefix="amplrg_"))
    except Exception:
        pass
    return ampl


def solve_case(ampl, world, h2ready, tstar, committed):
    """One solve; returns (ok, results, builds)."""
    ampl.eval(model_text(world, h2ready, tstar, committed))
    status = ampl.get_value("solve_result")
    if status != "solved":
        return False, {"status": status}, {}
    g = ampl.get_value
    pv_cost = g("sum{t in T} discount_factor[t] * (total_cost[t] + ocapex_h2elec[t]*pay_h2elec_extra[t]"
                " + ocapex_h2re[t]*pay_h2re_extra[t] + ocapex_h2dri[t]*pay_h2dri_extra[t]"
                f" + {IMPORT_REPORT}*steel_import[t])")
    pv_steel = g("sum{t in T} discount_factor[t] * (total_steel[t] + steel_import[t])")
    res = {"status": "solved", "pv_cost_B": pv_cost / 1e9, "lcop_pv": pv_cost / pv_steel,
           "slack_Mt": g("emis_slack") / 1e6, "import_Mt": g("sum{t in T} steel_import[t]") / 1e6,
           "ccs_Mt": g("sum{t in T} total_ccs[t]") / 1e6,
           "int_achieved": g("(sum{t in T} total_emissions[t]) / (sum{t in T} total_steel[t])")}
    builds = {}
    for c in BUILD_CLASSES:
        df = ampl.get_variable(f"build_{c}").get_values().to_pandas()
        builds[c] = {int(y): float(v) for y, v in zip(df.index, df.iloc[:, 0])}

    stranded = {c: 0.0 for c in BUILD_CLASSES}
    stranded_pv = {c: 0.0 for c in BUILD_CLASSES}
    committed_value = 0.0
    if tstar > 2025.5:                      # value committed capacity that is never used
        for c in BUILD_CLASSES:
            amount = sum(v for y, v in committed.get(c, {}).items() if y < tstar)
            value = g(f"sum{{t in T: t < {int(tstar)}}} {OCAPEX[c]} * committed_build_{c}[t]")
            value_pv = g(f"sum{{t in T: t < {int(tstar)}}} discount_factor[t] * {OCAPEX[c]} * committed_build_{c}[t]")
            committed_value += value
            if c in PEAK_USE:
                peak = g(f"max{{t in T}} ({PEAK_USE[c]})")
                if c in STEEL_ROUTES:       # capacity needed for that output: plants run at most at util_max
                    peak /= g("if h2_ramp_mode = 0 then 1 else util_max")
            elif c == "h2re":
                peak = g("h2_kw_per_t") * g("max{t in T} (h2dri_h2_in[t] + bf_h2_in[t])")
            else:
                peak = 0.0
            idle = max(0.0, amount - max(0.0, peak)) / amount if amount > 1e-3 else 0.0
            stranded[c] = value * idle
            stranded_pv[c] = value_pv * idle
    res["committed_B"] = committed_value / 1e9
    res["stranded_B"] = sum(stranded.values()) / 1e9
    for col, classes in STRANDED.items():
        res[col] = sum(stranded[c] for c in classes) / 1e9
    # Present value at 2025, and per t of steel (no salvage credit)
    res["stranded_pv_B"] = sum(stranded_pv.values()) / 1e9
    res["stranded_pv_per_t"] = sum(stranded_pv.values()) / pv_steel
    for col, classes in STRANDED_PV.items():
        res[col] = sum(stranded_pv[c] for c in classes) / 1e9
    return True, res, builds


def stitch(prev, window, lo, hi):
    """Builds before lo from prev, builds in [lo, hi) from window."""
    out = {}
    for c in BUILD_CLASSES:
        m = {y: v for y, v in prev.get(c, {}).items() if y < lo}
        m.update({y: v for y, v in window.get(c, {}).items() if lo <= y < hi})
        out[c] = m
    return out


def _init():
    _world.ampl = None
    mp.util.Finalize(None, _close, exitpriority=10)


def _close():
    if getattr(_world, "ampl", None) is not None:
        try:
            _world.ampl.close()
        except Exception:
            pass
        _world.ampl = None


def _solve(run_id, kind, n, wid, R, w, belief, tstar, committed):
    row = {"run_id": run_id, "kind": kind, "n_reviews": n, "wid": wid, "realized": R,
           "belief": belief, "tstar": tstar, **w}
    t0 = time.time()
    for attempt in range(3):                # retry transient failures (e.g. licence check)
        try:
            if _world.ampl is None:
                time.sleep(random.uniform(0, 5))
                _world.ampl = new_ampl()
            ok, res, builds = solve_case(_world.ampl, w, belief, tstar, committed)
            break
        except Exception as exc:
            _close()
            ok, res, builds = False, {"status": f"ERROR: {type(exc).__name__}: {exc}"[:200]}, {}
            time.sleep(2)
    row.update(res)
    row["solve_s"] = round(time.time() - t0, 2)
    return ok, row, builds


def _world(job):
    """All 10 solves of one world."""
    R, wid, w, plan = job
    rows = [_solve(f"pf_{wid}", "pf", None, wid, R, w, R, 2025, {})[1],
            _solve(f"norec_{wid}", "norec", 0, wid, R, w, R, END, plan)[1]]
    history, prior, ok_chain = plan, C, True
    for i, t_k in enumerate(CHECKPOINTS):
        next_t = CHECKPOINTS[i + 1] if i + 1 < len(CHECKPOINTS) else None
        belief = belief_at(t_k, R, prior, next_t)
        kind, n = ("final" if next_t is None else f"chk{t_k}"), i + 1
        if ok_chain:
            ok, row, window = _solve(f"{kind}_{wid}", kind, n, wid, R, w, belief, t_k, history)
            rows.append(row)
            ok_chain = ok
        else:
            rows.append({"run_id": f"{kind}_{wid}", "kind": kind, "n_reviews": n, "wid": wid,
                         "realized": R, "belief": belief, "tstar": t_k, **w, "status": "skipped"})
        if ok_chain:
            rows.append(_solve(f"settle_n{n}_{wid}", f"settle_n{n}", n, wid, R, w, R, END,
                               stitch(history, window, t_k, END))[1])
            if next_t is not None:
                history = stitch(history, window, t_k, next_t)
        else:
            rows.append({"run_id": f"settle_n{n}_{wid}", "kind": f"settle_n{n}", "n_reviews": n,
                         "wid": wid, "realized": R, "belief": "true", "tstar": t_k, **w,
                         "status": "skipped"})
        prior = belief
    return rows


# --- Runs ---
def run(args):
    if args.fresh:
        PROGRESS.unlink(missing_ok=True)
    elif OUT.exists() and not PROGRESS.exists():
        print(f"already done: {OUT.name} exists. Use --fresh to solve everything again.")
        return 0
    _init()
    print(f"commitment plan (C={C}) under {BACKDROP}", flush=True)
    ok, res, plan = _solve("plan", "plan", None, "plan", C, BACKDROP, C, 2025, {})[0:3]
    _close()
    if not ok:
        raise SystemExit(f"plan solve failed: {res}")
    print(f"  plan: LCOP {res['lcop_pv']:.2f} $/t, intensity {res['int_achieved']:.3f}", flush=True)

    worlds = [(yr, wid, w, plan) for yr in ARRIVAL_YEARS for wid, w in worlds_for(yr, args.worlds)]
    done = set()
    if PROGRESS.exists():                              # continue an interrupted run
        with open(PROGRESS, newline="") as fh:
            rows = list(csv.DictReader(fh))
        bad = {r["wid"] for r in rows if r["status"].startswith(("ERROR", "skipped"))}
        kept = [r for r in rows if r["wid"] not in bad]
        per = {}
        for r in kept:
            per[r["wid"]] = per.get(r["wid"], 0) + 1
        done = {wid for wid, k in per.items() if k == 10}
        kept = [r for r in kept if r["wid"] in done]  # incomplete or failed worlds are solved again
        with open(PROGRESS, "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
            wr.writeheader()
            wr.writerows(kept)
        print(f"resume: {len(done)} worlds done", flush=True)
    todo = [j for j in worlds if j[1] not in done]
    print(f"{len(worlds)} worlds ({args.worlds}/yr x {len(ARRIVAL_YEARS)} arrival years) x 10 solves; "
          f"{len(todo)} to go", flush=True)

    mode = "a" if done else "w"
    t0, n_err = time.time(), 0
    with open(PROGRESS, mode, newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if mode == "w":
            wr.writeheader()
        pool = mp.Pool(args.jobs, initializer=_init)
        try:
            for i, rows in enumerate(pool.imap_unordered(_world, todo, chunksize=1), 1):
                wr.writerows(rows)
                n_err += sum(str(r.get("status", "")).startswith(("ERROR", "skipped")) for r in rows)
                if i % 10 == 0 or i == len(todo):
                    fh.flush()
                    rate = i / (time.time() - t0)
                    print(f"  {i:>5}/{len(todo)} worlds  {rate * 60:5.1f}/min  "
                          f"ETA {(len(todo) - i) / rate / 60:5.1f} min  failed rows {n_err}", flush=True)
        finally:
            pool.close()
            pool.join()
    if n_err:
        print(f"{n_err} rows failed; run again to retry their worlds. xlsx not written.")
        return 1
    import pandas as pd
    write_workbook(pd.read_csv(PROGRESS))
    PROGRESS.unlink()
    return 0


# --- Cohorts and review stages ---
STAGES = {"norec": 0, "settle_n1": 1, "settle_n2": 2, "settle_n3": 3, "settle_n4": 4}
COHORTS = [(2030, 2034), (2035, 2039), (2040, 2044), (2045, 2049)]


def write_workbook(d):
    import pandas as pd
    with pd.ExcelWriter(OUT) as xw:
        d.to_excel(xw, sheet_name="solves", index=False)
    print(f"written: {OUT}")


def set_tag(tag):
    """Point OUT and PROGRESS at regret_<tag>.xlsx (used by --tag and by run_inaction.py)."""
    global OUT, PROGRESS
    if tag:
        OUT = HERE / f"regret_{tag}.xlsx"
        PROGRESS = HERE / f"regret_{tag}_progress.csv"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--worlds", type=int, default=N_PER_YEAR, help="worlds per arrival year")
    p.add_argument("--fresh", action="store_true", help="discard earlier results and solve everything again")
    p.add_argument("--tag", help="write regret_<tag>.xlsx instead of regret.xlsx (keeps earlier results)")
    args = p.parse_args()
    set_tag(args.tag)
    keep_awake()
    try:
        return run(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    rc = main()
    pause_if_double_clicked()
    raise SystemExit(rc)
