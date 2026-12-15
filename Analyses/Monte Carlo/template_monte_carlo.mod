# =====================================================================
# Monte Carlo (cost only) -- settings held fixed in every solve.
#
# Included by run_monte_carlo.py AFTER Model/model.mod and the two supply files;
# run_monte_carlo.py then sets the pathway's lever levels and the world's
# five uncertain inputs (fuel prices, theta_tech, theta_ccs) solve by solve.
# =====================================================================
let real_discount_rate  := 0.06;  # real social discount rate (Murty 2018, 2020)
let whr_ccs_integration := 1;     # CCS regeneration steam may use the waste-heat pool
let theta_ccs_steam     := 0.5;   # regeneration steam on the central path in every world (as in the
                                  # feasibility sweep); theta_ccs moves CCS capital and T&S cost only
