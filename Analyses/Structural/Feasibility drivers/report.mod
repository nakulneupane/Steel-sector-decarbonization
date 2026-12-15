# =====================================================================
# Post-solve metrics recorded by run_feasibility_drivers.py for each feasible cell.
# Read after `solve`; it only computes, it writes nothing.
# =====================================================================

# Domestic supply, t/yr; use above it is imported
param ng_domestic := 0.5 * n5_ng_cap[2025];                   # gas: half of steel's 2025 allotment (about half of India's gas is domestic)
param ccoal_domestic{t in T} := 6000000 * 1.075^(t-2025);     # coking coal: 6 Mt, +7.5 %/yr (FY18-FY25 production growth)

# Cumulative imports 2025-2050, t, and import bills, $
param m_cum_ng_import;
param m_cum_ccoal_import;
param m_cum_ng_bill;
param m_cum_ccoal_bill;
let m_cum_ng_import    := sum{t in T} max(0, ngdri_ng_in[t] - ng_domestic);
let m_cum_ccoal_import := sum{t in T} max(0, coking_coal_in[t] - ccoal_domestic[t]);
let m_cum_ng_bill      := sum{t in T} max(0, ngdri_ng_in[t] - ng_domestic) * n5_cost_NG[t] * ng_mmbtu_per_t;
let m_cum_ccoal_bill   := sum{t in T} max(0, coking_coal_in[t] - ccoal_domestic[t]) * ng_cost_ccoal;

# Levelised cost of production ($/tCS), cumulative CO2 (t) and average intensity (tCO2/tCS)
param m_lcop;
param m_cum_co2;
param m_avg_emis;
let m_lcop :=
    (if (sum{t in T} discount_factor[t]*total_steel[t]) > 0
        then (sum{t in T} discount_factor[t]*total_cost[t])
           / (sum{t in T} discount_factor[t]*total_steel[t]) else 0);
let m_cum_co2  := sum{t in T} total_emissions[t];
let m_avg_emis :=
    (if (sum{t in T} total_steel[t]) > 0
        then (sum{t in T} total_emissions[t]) / (sum{t in T} total_steel[t]) else 0);

# Route shares of crude steel output in 2050
param m_sh_bof;
param m_sh_cdri;
param m_sh_ngdri;
param m_sh_h2;
param m_sh_scrap;
let m_sh_bof   := if total_steel[2050] > 0 then steel_bof[2050]/total_steel[2050] else 0;
let m_sh_cdri  := if total_steel[2050] > 0 then coaldri_output[2050]/total_steel[2050] else 0;
let m_sh_ngdri := if total_steel[2050] > 0 then ngdri_output[2050]/total_steel[2050] else 0;
let m_sh_h2    := if total_steel[2050] > 0 then h2dri_output[2050]/total_steel[2050] else 0;
let m_sh_scrap := if total_steel[2050] > 0 then steel_scrap_eaf[2050]/total_steel[2050] else 0;
