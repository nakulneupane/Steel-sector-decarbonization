#!/usr/bin/env python3
"""Reads: ../Feasibility drivers/feasibility_drivers.xlsx (sheet raw_matrix)
Writes: delay.xlsx (sheet feasible_cells)
"""
import pathlib
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))                    # Analyses/: run_helpers.py
from run_helpers import pause_if_double_clicked   # noqa: E402
FEAS_XLSX = HERE.parent / "Feasibility drivers" / "feasibility_drivers.xlsx"
OUT = HERE / "delay.xlsx"

def feasible_cells(df):
    """Feasible combinations for each target and H2 start year."""
    out = df.groupby(["avg_emi", "h2_start"])["feasible"].sum().astype(int)
    return out.rename("feasible_cells").reset_index()


def main():
    df = pd.read_excel(FEAS_XLSX, sheet_name="raw_matrix", usecols=["avg_emi", "h2_start", "solve_result"])
    df["feasible"] = df["solve_result"].eq("solved")
    out = feasible_cells(df)
    out.to_excel(OUT, sheet_name="feasible_cells", index=False)
    print(out.to_string(index=False))
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
    pause_if_double_clicked()
