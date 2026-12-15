# --- Carbon capture: parameters ---
# Two limits: physical capture (fc_max x capture-ready share of each route's CO2)
# and a sector-wide deployment ceiling (ccs_avail x capturable CO2).
param fc_max := 0.9;   # Capture rate on the capture-ready stream
param ccs_share_bf    default 0.67;
param ccs_share_cdri  default 0.67;
param ccs_share_ngdri default 0.90;

# --- Capturable CO2 by route ---
s.t. co2_capturable_bf_def{t in T}:
    co2_capturable_bf[t] =
        coking_coal_in[t] * ef_ccoal + bf_coalpci_in[t] * ef_pci
      + (sinter_lime_in[t] + bf_lime_in[t] + bof_lime_in[t]) * ef_lime;        # eq84 base

s.t. co2_capturable_cdri_def{t in T}:
    co2_capturable_cdri[t] =
        coaldri_coal_in[t] * ef_ncoal + (n7_cs*coaldri_output[t]) * ef_ncoal
      + (n7_ls*coaldri_output[t]) * ef_lime;                     # eq85 base

s.t. co2_capturable_ngdri_def{t in T}:
    co2_capturable_ngdri[t] =
        ngdri_ng_in[t] * ef_ng + (n7_cs*ngdri_output[t]) * ef_ncoal
      + (n7_ls*ngdri_output[t]) * ef_lime;                       # eq86 base

# --- Physical capture limit by route ---
s.t. ccs_bf_cap{t in T}:
    ccs_bf[t]    <= fc_max * ccs_share_bf * co2_capturable_bf[t];             # eq84
s.t. ccs_cdri_cap{t in T}:
    ccs_cdri[t]  <= fc_max * ccs_share_cdri * co2_capturable_cdri[t];           # eq85
s.t. ccs_ngdri_cap{t in T}:
    ccs_ngdri[t] <= fc_max * ccs_share_ngdri * co2_capturable_ngdri[t];          # eq86

# --- Deployment ceiling (zero before ccs_start, then linear to phi_2050 in 2050) ---
param ccs_start default 2035;
param phi_2050 default 0.25;
param ccs_avail{t in T} :=
    if t < ccs_start then 0
    else phi_2050 * (t - ccs_start + 1) / (2050 - ccs_start + 1);

s.t. ccs_sector_ceiling{t in T}:
    ccs_bf[t] + ccs_cdri[t] + ccs_ngdri[t]
      <= ccs_avail[t] * (co2_capturable_bf[t] + co2_capturable_cdri[t] + co2_capturable_ngdri[t]);

# --- Captured CO2 ---
s.t. total_captured_co2{t in T}:
   ccs_bf[t] +ccs_cdri[t] +ccs_ngdri[t]  - total_ccs[t] = 0;           # eq87

# --- Capture power ---
s.t. power_capture{t in T}:
  ccs_kwh_bf*ccs_bf[t] + ccs_kwh_cdri*ccs_cdri[t] + ccs_kwh_ngdri*ccs_ngdri[t]
  - power_ccs[t] = 0;                                                   # eq88

# --- Regeneration steam ---
s.t. ccs_steam_balance{t in T}:
  ccs_steam_bf_t[t]*ccs_bf[t] + ccs_steam_cdri_t[t]*ccs_cdri[t] + ccs_steam_ngdri_t[t]*ccs_ngdri[t]
  = ccs_steam_whr[t] + ccs_steam_boiler[t];                             # eq88b
