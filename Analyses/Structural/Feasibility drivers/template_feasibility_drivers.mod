# =====================================================================
# Feasibility drivers -- settings held fixed in every cell of the sweep.
#
# Included by run_feasibility_drivers.py AFTER Model/model.mod and the two supply files
# (supply/ccoal_*.mod, supply/ng_*.mod); run_feasibility_drivers.py then sets the nine levers
# and the emission target cell by cell.
#
# The sweep varies only what policy controls. Learning rates for H2 and
# CCS depend on global technology progress, not Indian policy, so they are
# held at their central values here and varied in the Monte Carlo instead.
# =====================================================================
let theta_tech          := 0.5;   # H2 / renewables learning (central)
let theta_ccs           := 0.5;   # CCS learning (central)
let whr_ccs_integration := 1;     # CCS regeneration steam may use the waste-heat pool
