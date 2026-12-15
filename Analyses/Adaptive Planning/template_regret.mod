# =====================================================================
# Regret ladder -- settings held fixed in every solve.
#
# Inserted by run_regret.py after Model/model.mod and the world's supply files;
# run_regret.py then sets the world's uncertain inputs, the H2 start year the
# planner believes in, and the commitments carried over from earlier decisions.
# =====================================================================
let avg_emi             := 1.8;        # emission target, tCO2/tCS
let cap_add_common      := 30000000;   # build budget, t/yr ("mid")
let h2_ref_cap          := 2000000;    # H2 supply ramp ("medium")
let legacy_phaseout     := 0;          # legacy fleet retires at end of life
let phi_2050            := 0.25;       # CCS ceiling, share of emissions captured in 2050
let whr_ccs_integration := 1;          # CCS regeneration steam may use the waste-heat pool
let theta_ccs_steam     := 0.5;        # regeneration steam on the central path, as in the Monte Carlo
