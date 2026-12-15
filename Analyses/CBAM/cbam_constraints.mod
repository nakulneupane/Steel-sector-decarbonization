# =====================================================================
# CBAM study: replace the emission target with the EU CBAM route benchmarks in one year.
#
# Included after Model/model.mod, the supply files and the sweep template. Drops the cumulative
# emission target and the rule that intensity may not rise, then requires that in cbam_year the
# direct (scope 1) CO2 after capture of BF-BOF and of DRI-EAF, per tonne of their crude steel, is
# at or below the CBAM benchmark (1.370 and 0.481). Scrap-EAF is not checked. Purchased electricity is not counted (CBAM counts direct emissions for
# steel). A route that produces nothing in cbam_year meets its benchmark trivially.
#
# Route assignment of direct CO2 as in ../extra results/CBAM benchmarks/cbam_report.mod.
# CO2 from the CCS back-up boiler is shared among the capturing routes by a variable split
# bounded by each route's regeneration steam (the solver picks the split; a linear stand-in
# for the proportional split used in the report).
# =====================================================================
drop avg_emis_cap_total;
drop emission_monotonic;

set CB_R := {"bof", "cdri", "ngdri", "h2dri", "scrap"};
param cbam_year default 2030;
param cbam_dri_combined default 1;     # 1 (used): the DRI fleet average meets 0.481; 0: each DRI route does
param cb_bench{r in CB_R} := if r = "bof" then 1.370 else if r = "scrap" then 0.072 else 0.481;
param cb_pf := ng_pell_fuel * ef_ncoal / 24;                               # pellet firing, tCO2/t pellet
param cb_eaf := n7_cs * ef_ncoal + n7_ls * ef_lime + n7_eltrd * ef_eltrd;  # electric melting of DRI, tCO2/tCS
param cb_beff := ng_co2_gj / ccs_boiler_eff;                               # back-up boiler, tCO2/GJ steam

var cb_boil{CB_R} >= 0;                # back-up boiler CO2 assigned to each route in cbam_year, t
s.t. cb_boil_total:
    sum{r in CB_R} cb_boil[r] = cb_beff * ccs_steam_boiler[cbam_year];
s.t. cb_boil_bof:   cb_boil["bof"]   <= cb_beff * ccs_steam_bf_t[cbam_year]    * ccs_bf[cbam_year];
s.t. cb_boil_cdri:  cb_boil["cdri"]  <= cb_beff * ccs_steam_cdri_t[cbam_year]  * ccs_cdri[cbam_year];
s.t. cb_boil_ngdri: cb_boil["ngdri"] <= cb_beff * ccs_steam_ngdri_t[cbam_year] * ccs_ngdri[cbam_year];
s.t. cb_boil_none{r in {"h2dri", "scrap"}}: cb_boil[r] = 0;

var cb_d{CB_R};                        # direct CO2 after capture in cbam_year, t
s.t. cb_d_bof: cb_d["bof"] =
    coking_coal_in[cbam_year] * ef_ccoal + bf_coalpci_in[cbam_year] * ef_pci
  + (sinter_lime_in[cbam_year] + bf_lime_in[cbam_year] + bof_lime_in[cbam_year]) * ef_lime
  + bf_pellets_in[cbam_year] * cb_pf + ef_breeze * (sinter_breeze_in[cbam_year] - coke_breeze_out[cbam_year])
  - ccs_bf[cbam_year] + cb_boil["bof"];
s.t. cb_d_cdri: cb_d["cdri"] =
    coaldri_coal_in[cbam_year] * ef_ncoal + coaldri_output[cbam_year] * cb_eaf
  + coaldri_pellets_in[cbam_year] * cb_pf - ccs_cdri[cbam_year] + cb_boil["cdri"];
s.t. cb_d_ngdri: cb_d["ngdri"] =
    ngdri_ng_in[cbam_year] * ef_ng + ngdri_output[cbam_year] * cb_eaf
  + ngdri_pellets_in[cbam_year] * cb_pf - ccs_ngdri[cbam_year] + cb_boil["ngdri"];
s.t. cb_d_h2dri: cb_d["h2dri"] =
    h2dri_output[cbam_year] * cb_eaf + h2dri_pellets_in[cbam_year] * cb_pf;
s.t. cb_d_scrap: cb_d["scrap"] =
    scrap_eaf_coal_in[cbam_year] * ef_ncoal + scrap_eaf_lime_in[cbam_year] * ef_lime
  + scrap_eaf_electrode_in[cbam_year] * ef_eltrd;

# Scrap-EAF is not checked: its direct intensity is fixed by the input coefficients at 0.080
# (charge carbon, limestone, electrodes), above the 0.072 benchmark, so it could never comply.
# Which benchmarks apply: 0 both, 1 BF-BOF only, 2 DRI-EAF only.
param cbam_check default 0;
s.t. cbam_bof  {i in 1..1: cbam_check in {0, 1}}:
    cb_d["bof"] <= cb_bench["bof"] * steel_bof[cbam_year];
s.t. cbam_cdri {i in 1..1: cbam_check in {0, 2} and cbam_dri_combined = 0}:
    cb_d["cdri"]  <= cb_bench["cdri"]  * coaldri_output[cbam_year];
s.t. cbam_ngdri{i in 1..1: cbam_check in {0, 2} and cbam_dri_combined = 0}:
    cb_d["ngdri"] <= cb_bench["ngdri"] * ngdri_output[cbam_year];
s.t. cbam_h2dri{i in 1..1: cbam_check in {0, 2} and cbam_dri_combined = 0}:
    cb_d["h2dri"] <= cb_bench["h2dri"] * h2dri_output[cbam_year];
s.t. cbam_dri  {i in 1..1: cbam_check in {0, 2} and cbam_dri_combined = 1}:
    cb_d["cdri"] + cb_d["ngdri"] + cb_d["h2dri"]
    <= 0.481 * (coaldri_output[cbam_year] + ngdri_output[cbam_year] + h2dri_output[cbam_year]);
