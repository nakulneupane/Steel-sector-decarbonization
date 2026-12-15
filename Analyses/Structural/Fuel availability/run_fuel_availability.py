#!/usr/bin/env python3
"""Reads: ../Feasibility drivers/feasibility_drivers.xlsx (sheet raw_matrix)
Writes: fuel_availability.xlsx (sheet by_level)
"""
import pathlib
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
FD = HERE.parent / "Feasibility drivers"
FEAS_XLSX = FD / "feasibility_drivers.xlsx"
OUT = HERE / "fuel_availability.xlsx"

LEVELS = ["scarce", "midlow", "midhigh", "abundant"]       # lowest to highest availability
OTHER_LEVELS = ["scarce", "abundant"]                      # levels of the other fuel compared
TARGETS = [1.6, 1.8, 2.0]                                  # emission targets, tCO2/tCS
# fuel: (raw_matrix column, import column, bill column)
FUELS = {
    "Coking coal": ("ccoal", "cum_ccoal_import", "cum_ccoal_bill"),
    "Natural gas": ("ng", "cum_ng_import", "cum_ng_bill"),
}
OTHER = {"ccoal": "ng", "ng": "ccoal"}


def main():
    cols = ["ccoal", "ng", "avg_emi", "solve_result",
            "cum_ccoal_import", "cum_ng_import", "cum_ccoal_bill", "cum_ng_bill"]
    df = pd.read_excel(FEAS_XLSX, sheet_name="raw_matrix", usecols=cols)
    df["feasible"] = df["solve_result"].eq("solved")

    rows = []
    for fuel, (col, imp_col, bill_col) in FUELS.items():
        for ef in TARGETS:
            for other in OTHER_LEVELS:
                sub = df[(df["avg_emi"] == ef) & (df[OTHER[col]] == other)]
                for lvl in LEVELS:
                    cells = sub[sub[col] == lvl]
                    ok = cells[cells["feasible"]]
                    rows.append({
                        "fuel": fuel, "level": lvl, "other_level": other, "avg_emi": ef,
                        "feasible_pct": 100 * len(ok) / len(cells),
                        "median_import_Gt": pd.to_numeric(ok[imp_col]).median() / 1e9,
                        "median_bill_bn_usd": pd.to_numeric(ok[bill_col]).median() / 1e9,
                    })
    out = pd.DataFrame(rows)
    out.to_excel(OUT, sheet_name="by_level", index=False)
    print(out.round(3).to_string(index=False))
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
