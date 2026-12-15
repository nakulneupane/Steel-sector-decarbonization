# Central-case inputs, applied after definitions.mod. Studies override them.

# --- Learning (0 = none, 1 = fast) ---
let theta_grid := 0.5;    # Grid decarbonisation and tariff
let theta_tech := 0.5;    # Electrolyser and renewable capital cost
let theta_ccs  := 0.5;    # Carbon capture

# --- Demand ---
let base_demand := 152200000;
let growth_rate := 0.05;      # Used only when dem_profile = 0
param avg_emi   default 1.8;  # Emission target, average tCO2/tCS over 2025-2050

# --- Natural gas price ---
let {t in T} n5_cost_NG[t] := 12;    # $/MMBtu, constant over time

# --- Hydrogen ---
let ng_h2_start_year := 2030;
param H2_cap := 1500000;      # H2 ramp scale, used only when h2_ramp_mode = 1
s.t. No_H2_Before{t in T: t < ng_h2_start_year}:    # No H2-DRI before the start year
    h2dri_h2_in[t] = 0;

# --- Scrap ---
let n8_scrap_rate := 0.05;    # Growth of available scrap, 1/yr
let ng_cost_scrap := 400;     # $/t
let n8_scrap_seed := 37000000;    # Scrap available in 2025, t/yr

# --- Fuel supply ---
# Coking coal and gas caps are set by each study (Analyses/Structural/Feasibility drivers/supply/)
