# --- Waste heat recovery: BF-BOF waste gas ---
s.t. bf_bof_waste_heat_balance{t in T}:
      cog_out[t]
    + bfg_out[t]
    + bofgas_out[t]
    - cokeov_cog_in[t]
    - bf_cog_in[t]
    - bof_cog_in[t]
    - bfg_in[t]
    - cokeov_bfg_in[t]
    - wasteheat_bf_bof[t]
    = 0;                                                          # eq78

# --- Waste heat recovery: EAF waste gas ---
s.t. eaf_waste_heat_balance{t in T}:
    eafgas_out[t] - wasteheat_eaf[t] = 0;                         # eq79

s.t. scrap_eaf_wasteheat_balance{t in T}:
    scrap_eaf_gas_out[t] - scrap_eaf_wasteheat[t] = 0;            # eq80

# --- Available waste gas ---
s.t. available_waste_stream{t in T}:
    (wasteheat_bf_bof[t] + wasteheat_eaf[t]
      + scrap_eaf_wasteheat[t])  - whr_available_gas[t] = 0;   # eq81

# --- Allocation to power and CCS steam ---
s.t. whr_pool_alloc{t in T}:
    whr_gas_to_power[t] + whr_gas_to_steam[t] <= whr_available_gas[t] * n9_whr[t];  # eq81b

# --- CCS integration switch (1 = CCS steam may use the waste-heat pool, 0 = boiler only) ---
param whr_ccs_integration default 1;
s.t. whr_integration_switch{t in T}:
    whr_gas_to_steam[t] <= whr_ccs_integration * whr_available_gas[t] * n9_whr[t];

# --- WHR power ---
s.t. whr_power_balance{t in T}:
    whr_gas_to_power[t] * 277.78 * n9_eta - whr_power_generated[t] = 0; # eq82

# --- Regeneration steam from waste heat ---
s.t. ccs_steam_whr_def{t in T}:
    whr_steam_eff * whr_gas_to_steam[t] - ccs_steam_whr[t] = 0;   # eq82b
