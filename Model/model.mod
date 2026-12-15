# Steel decarbonisation model. Each study's run script loads this file, applies its settings, then solves.
# AMPL resolves include paths from its working directory: run it from the folder that holds Model/ and Analyses/.

reset;
option presolve_eps 1e-9;   # absorbs ~1e-16 rounding in the 2025 starting-share equalities
set T ordered := 2025..2050;

# --- Definitions, variables, parameters ---
include Model/definitions.mod;
include Model/variables.mod;
include Model/parameters.mod;

# --- Process chain ---
include Model/modules/a_coke.mod;
include Model/modules/b_sinter.mod;
include Model/modules/c_pellets_bf.mod;
include Model/modules/d_blast_furnace.mod;
include Model/modules/e_bof.mod;
include Model/modules/f_pellets_coaldri.mod;
include Model/modules/g_pellets_ngdri.mod;
include Model/modules/h_pellets_h2dri.mod;
include Model/modules/i_dri_coal.mod;
include Model/modules/j_dri_ng.mod;
include Model/modules/k_dri_h2.mod;
include Model/modules/l_eaf_dri.mod;
include Model/modules/m_scrap_eaf.mod;
include Model/modules/n_steel_balance.mod;

# --- Cross-cutting systems ---
include Model/modules/q_carbon_capture.mod;
include Model/modules/o_waste_heat.mod;
include Model/modules/p_power_balance.mod;
include Model/modules/v_capacity.mod;
include Model/modules/r_cost.mod;
include Model/modules/s_emissions.mod;
include Model/modules/t_additional_constraints.mod;

# --- Objective ---
param discount_factor{t in T} :=
    1 / (1 + real_discount_rate)^(ord(t) - 1);

minimize obj:
    sum {t in T} discount_factor[t] * total_cost[t];
