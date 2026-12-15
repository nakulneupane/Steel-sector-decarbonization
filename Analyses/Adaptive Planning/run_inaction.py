#!/usr/bin/env python3
"""Reads: regret.xlsx (perfect-foresight solves), ../../Model/model.mod, ../Structural/Feasibility drivers/supply/*.mod
Writes: inaction.xlsx (sheets solves, regret_by_cohort)
"""
import argparse
import csv
import multiprocessing as mp
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from run_helpers import keep_awake, pause_if_double_clicked   # noqa: E402
import run_regret as rr                                       # noqa: E402

OUT = HERE / "inaction.xlsx"
PROGRESS = HERE / "inaction_progress.csv"                   # working file; removed when the xlsx is written
REGRET = rr.OUT                                             # regret.xlsx: perfect foresight and acting
NEVER = 2051                                                # H2 start year meaning "never within the horizon"


def _world_inaction(job):
    """Solves of one world: norec, and with ladder the reviews and settles."""
    R, wid, w, plan, ladder = job
    rows = [rr._solve(f"norec_{wid}", "norec", 0, wid, R, w, R, rr.END, plan)[1]]
    if not ladder:
        return rows
    history, prior, ok_chain = plan, NEVER, True
    for i, t_k in enumerate(rr.CHECKPOINTS):
        next_t = rr.CHECKPOINTS[i + 1] if i + 1 < len(rr.CHECKPOINTS) else None
        belief = R if R <= t_k else prior               # "never" until hydrogen has arrived
        kind, n = ("final" if next_t is None else f"chk{t_k}"), i + 1
        if ok_chain:
            ok, row, window = rr._solve(f"{kind}_{wid}", kind, n, wid, R, w, belief, t_k, history)
            rows.append(row)
            ok_chain = ok
        else:
            rows.append({"run_id": f"{kind}_{wid}", "kind": kind, "n_reviews": n, "wid": wid,
                         "realized": R, "belief": belief, "tstar": t_k, **w, "status": "skipped"})
        if ok_chain:
            rows.append(rr._solve(f"settle_n{n}_{wid}", f"settle_n{n}", n, wid, R, w, R, rr.END,
                                  rr.stitch(history, window, t_k, rr.END))[1])
            if next_t is not None:
                history = rr.stitch(history, window, t_k, next_t)
        else:
            rows.append({"run_id": f"settle_n{n}_{wid}", "kind": f"settle_n{n}", "n_reviews": n,
                         "wid": wid, "realized": R, "belief": "true", "tstar": t_k, **w, "status": "skipped"})
        prior = belief
    return rows


def compare(inact):
    """Mean regret and stranded capital per cohort and number of reviews, acting vs inaction."""
    import pandas as pd
    act = pd.read_excel(REGRET, sheet_name="solves")
    pf = act[(act.kind == "pf") & (act.status == "solved")].set_index("wid").lcop_pv
    rows = []
    for label, d in (("act (H2 from 2030)", act), ("inaction (no H2)", inact)):
        d = d[(d.status == "solved") & d.kind.isin(rr.STAGES)].copy()
        d["n"] = d.kind.map(rr.STAGES)
        d["regret"] = d.lcop_pv - pf.reindex(d.wid).values
        for lo, hi in rr.COHORTS:
            c = d[d.realized.astype(int).between(lo, hi)]
            for n, s in c.groupby("n"):
                pv = {c_: s[c_].mean() for c_ in rr.STRANDED_PV} if "stranded_pv_B" in s else {}
                rows.append({"plan": label, "cohort": f"{lo}-{str(hi)[2:]}", "n_reviews": n,
                             "regret_mean": s.regret.mean(), **pv})
    return pd.DataFrame(rows)


def write_workbook(d):
    import pandas as pd
    cmp_ = compare(d)
    with pd.ExcelWriter(OUT) as xw:
        d.to_excel(xw, sheet_name="solves", index=False)
        cmp_.to_excel(xw, sheet_name="regret_by_cohort", index=False)
    print(cmp_[["plan", "cohort", "n_reviews", "regret_mean"]].round(2).to_string(index=False))
    print(f"written: {OUT}")


def run(args):
    import pandas as pd
    per_world = 9 if args.ladder else 1
    if args.fresh:
        PROGRESS.unlink(missing_ok=True)
    elif OUT.exists() and not PROGRESS.exists():
        have = pd.read_excel(OUT, sheet_name="solves", usecols=["kind"]).kind
        if not args.ladder or have.str.startswith("settle").any():
            print(f"already done: {OUT.name} exists. Use --fresh to solve again.")
            return 0
    rr._init()
    ok, res, plan = rr._solve("plan", "plan", None, "plan", NEVER, rr.BACKDROP, NEVER, 2025, {})[0:3]
    rr._close()
    if not ok:
        raise SystemExit(f"inaction plan solve failed: {res}")
    h2 = sum(sum(plan[c].values()) for c in rr.FINANCIAL)
    print(f"inaction plan: LCOP {res['lcop_pv']:.2f} $/t, intensity {res['int_achieved']:.3f}, "
          f"H2 capacity committed {h2:.3g}", flush=True)

    worlds = [(yr, wid, w, plan, args.ladder) for yr in rr.ARRIVAL_YEARS for wid, w in rr.worlds_for(yr, rr.N_PER_YEAR)]
    done = set()
    if PROGRESS.exists():                              # continue an interrupted run
        with open(PROGRESS, newline="") as fh:
            rows = list(csv.DictReader(fh))
        bad = {r["wid"] for r in rows if r["status"].startswith(("ERROR", "skipped"))}
        per = {}
        for r in rows:
            if r["wid"] not in bad:
                per[r["wid"]] = per.get(r["wid"], 0) + 1
        done = {wid for wid, k in per.items() if k == per_world}
        with open(PROGRESS, "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=rr.FIELDS, extrasaction="ignore")
            wr.writeheader()
            wr.writerows([r for r in rows if r["wid"] in done])
        print(f"resume: {len(done)} worlds done", flush=True)
    todo = [j for j in worlds if j[1] not in done]
    print(f"{len(worlds)} worlds x {per_world} solves; {len(todo)} worlds to go", flush=True)

    mode = "a" if done else "w"
    t0, n_err = time.time(), 0
    with open(PROGRESS, mode, newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=rr.FIELDS, extrasaction="ignore")
        if mode == "w":
            wr.writeheader()
        pool = mp.Pool(args.jobs, initializer=rr._init)
        try:
            for i, rows in enumerate(pool.imap_unordered(_world_inaction, todo, chunksize=1), 1):
                wr.writerows(rows)
                n_err += sum(str(r.get("status", "")).startswith(("ERROR", "skipped")) for r in rows)
                if i % 50 == 0 or i == len(todo):
                    fh.flush()
                    rate = i / (time.time() - t0)
                    print(f"  {i:>5}/{len(todo)} worlds  {rate * 60:6.1f}/min  "
                          f"ETA {(len(todo) - i) / rate / 60:5.1f} min  failed rows {n_err}", flush=True)
        finally:
            pool.close()
            pool.join()
    if n_err:
        print(f"{n_err} rows failed; run again to retry their worlds. xlsx not written.")
        return 1
    plan_row = {"run_id": "plan", "kind": "plan", "wid": "plan", "realized": NEVER, "belief": NEVER,
                "tstar": 2025, **rr.BACKDROP, **res}
    d = pd.concat([pd.DataFrame([plan_row]), pd.read_csv(PROGRESS)], ignore_index=True)
    write_workbook(d)
    PROGRESS.unlink()
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-j", "--jobs", type=int, default=10)
    p.add_argument("--ladder", action="store_true", help="also solve the review ladder")
    p.add_argument("--fresh", action="store_true", help="discard earlier results and solve again")
    p.add_argument("--tag", help="write inaction_<tag>.xlsx and compare with regret_<tag>.xlsx (keeps earlier results)")
    args = p.parse_args()
    if args.tag:
        global OUT, PROGRESS, REGRET
        rr.set_tag(args.tag)
        OUT, PROGRESS, REGRET = HERE / f"inaction_{args.tag}.xlsx", HERE / f"inaction_{args.tag}_progress.csv", rr.OUT
    keep_awake()
    try:
        return run(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    rc = main()
    pause_if_double_clicked()
    raise SystemExit(rc)
