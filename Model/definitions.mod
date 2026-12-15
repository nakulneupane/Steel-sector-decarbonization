# Parameter definitions and defaults. Costs in constant 2025 USD; sources in the Supplementary Information.
# Time-varying coefficients are interpolated linearly between 2025 and 2050.

# --- Demand ---
param base_demand default 152200000;  # Crude steel output 2025, t
param growth_rate default 0.05;       # Demand growth when dem_profile = 0, 1/yr
param dem_profile default 1;          # 1 = logistic demand, 0 = constant growth
param dem_sat     default 680e6;      # Saturation demand, t/yr
param dem_g0      default 0.082;      # Initial demand growth, 1/yr
param dem_k  := dem_g0 / (1 - base_demand/dem_sat);
param dem_t0 := 2025 + log(dem_sat/base_demand - 1) / dem_k;
param dem{t in T} :=                  # Crude steel demand, t/yr
    if dem_profile = 0 then base_demand * (1 + growth_rate)^(ord(t) - 1)
    else dem_sat / (1 + exp(-dem_k * (t - dem_t0)));
param real_discount_rate default 0.06;   # Real discount rate

# --- Pellets and process gases ---
param ng_e_pell default 70;          # Pellet plant electricity, kWh/t pellet
param ng_pell_fuel default 1.6;      # Induration fuel, GJ/t pellet
param ng_ore_pell default 1.1;       # Iron ore fines, t/t pellet
param ng_cog_cv default 0.0176;      # Coke-oven gas heat value, GJ/Nm3
param ng_bfg_cv default 0.0033;      # Blast-furnace gas heat value, GJ/Nm3
param ng_bofg_cv default 0.008;      # BOF gas heat value, GJ/Nm3
param ng_sintgas_cv default 0.0006;  # Sinter off-gas heat value, GJ/Nm3

# --- Coke oven (per t coke) ---
param n0_e_c default 75;             # Electricity, kWh/t
param n0_cf default 1.47;            # Coking coal, t/t
param n0_br_c default 0.056;         # Coke breeze produced, t/t
param n0_tar_c default 0.04;         # Tar produced, t/t
param n0_cdq_whr{t in T} := 33 + (150 - 33)*(t - 2025)/25;  # Coke dry quenching power, kWh/t
param n0_cog_c default 440;          # Coke-oven gas produced, Nm3/t
param n0_rec_cog default 190;        # COG used for underfiring, Nm3/t
param n0_rec_bfg default 270;        # BFG used for underfiring, Nm3/t

# --- Sinter plant (per t sinter) ---
param n1_e_sint default 50;          # Electricity, kWh/t
param n1_lime_sint default 0.04;     # Limestone, t/t
param n1_ore_sint default 0.9;       # Iron ore fines, t/t
param n1_brz_sint_25 default 0.05;   # Coke breeze 2025, t/t
param n1_bio_sint_25 default 0;      # Biochar 2025, t/t
param n1_brz_sint_50 default 0.04;   # Coke breeze 2050, t/t
param n1_bio_sint_50 default 0.01;   # Biochar 2050, t/t
param n1_sintcool_whr{t in T} := 2 + (22 - 2)*(t - 2025)/25;  # Sinter-cooler power, kWh/t
param n1_sintgas_sint default 1800;  # Sinter off-gas produced, Nm3/t

# --- Blast furnace (per t hot metal) ---
param n2_e_hm default 55;            # Electricity, kWh/tHM
param n2_sint_hm default 1.15;       # Sinter, t/tHM
param n2_lime_hm default 0.025;      # Limestone, t/tHM
param n2_slag_hm default 0.3;        # Slag, t/tHM
param n2_pel_hm default 0.35;        # Pellets, t/tHM
param n2_ore_hm default 0.15;        # Lump ore, t/tHM
param n2_bfg_hm default 1500;        # BFG produced, Nm3/tHM
param n2_rec_bfg default 690;        # BFG used in hot stoves, Nm3/tHM
param n2_rec_cog default 30;         # COG used, Nm3/tHM
param n2_trt_whr{t in T} := 21 + (40 - 21)*(t - 2025)/25;   # Top-pressure recovery turbine power, kWh/tHM
param n2_coalpci_hm_25 default 0.11; # Pulverised coal injection 2025, t/tHM
param n2_biopci_hm_25 default 0;     # Biomass injection 2025, t/tHM
param n2_coalpci_hm_50 default 0.15; # Pulverised coal injection 2050, t/tHM
param n2_biopci_hm_50 default 0.04;  # Biomass injection 2050, t/tHM
param n2_coke_hm_25 default 0.47;    # Coke 2025, t/tHM
param n2_coke_hm_50 default 0.40;    # Coke 2050, t/tHM
param n2_h2_hm_25 default 0;         # Hydrogen injection 2025, t/tHM (not used)
param n2_h2_hm_50 default 0;         # Hydrogen injection 2050, t/tHM (not used)

# --- Basic oxygen furnace (per t crude steel) ---
param n3_e_bof default 174;          # Electricity, kWh/tCS
param n3_metallic_bof default 1.1;   # Metallic charge (hot metal + scrap), t/tCS
param n3_ls_bof default 0.075;       # Limestone, t/tCS
param n3_sl_bof default 0.15;        # Slag, t/tCS
param n3_bofg_bof default 100;       # BOF gas produced, Nm3/tCS
param n3_rec_cog default 65;         # COG used, Nm3/tCS

# --- Coal-based DRI (rotary kiln, per t DRI) ---
param n4_e_dri default 310;          # Electricity (kiln and induction-furnace melting), kWh/tDRI
param n4_pel_dri default 1.05;       # Pellets, t/tDRI
param n4_ore_dri default 0.55;       # Lump ore, t/tDRI
param n4_c_dri default 0.9;          # Coal, t/tDRI

# --- Natural-gas DRI (shaft furnace, per t DRI) ---
param n5_e_dri default 120;          # Electricity, kWh/tDRI
param n5_pel_dri default 1.5;        # Pellets, t/tDRI
param n5_ore_dri default 0;          # Lump ore, t/tDRI
param ng_gcv_gj_per_t := 1325 * 10000 * 4.1868e-6;   # Natural gas heat value (GCV), GJ/t
param ng_ncv_over_gcv default 0.90;                  # NCV/GCV ratio of natural gas
param n5_ng_dri_gj default 10.9;     # Natural gas (GCV), GJ/tDRI
param n5_ng_dri := n5_ng_dri_gj / ng_gcv_gj_per_t;  # Natural gas, t/tDRI
param n5_ng_cap {T} default 1e12;    # Gas available to steel, t/yr

# --- Hydrogen DRI (shaft furnace, per t DRI) ---
param n6_e_dri default 125;          # Electricity excluding electrolysis, kWh/tDRI
param n6_pel_dri default 1.5;        # Pellets, t/tDRI
param n6_ore_dri default 0;          # Lump ore, t/tDRI
param n6_h2_dri default 0.07;        # Hydrogen, t/tDRI
param ng_h2_start_year default 2040; # First year H2-DRI may operate

# --- Electric melting of DRI (per t crude steel) ---
param n7_e_eaf {t in T} :=
    664;                             # Electricity, kWh/tCS
param n7_dri_ratio default 1.1;      # Metallic charge (DRI + scrap), t/tCS
param n7_eltrd default 0.002;        # Graphite electrodes, t/tCS
param n7_ls default 0.09;            # Flux (limestone equivalent), t/tCS
param n7_cs default 0.02;            # Charge and injection carbon, t/tCS
param n7_ss default 0.15;            # Slag, t/tCS
param n7_eafg default 0;             # Recoverable off-gas energy, GJ/tCS

# --- Scrap-based EAF (per t crude steel) ---
param n8_e_eaf {t in T} :=
    590;                             # Electricity, kWh/tCS
param n8_phi_eaf default 1.1;        # Scrap, t/tCS
param n8_eltrd default 0.002;        # Graphite electrodes, t/tCS
param n8_ls default 0.06;            # Flux, t/tCS
param n8_cs default 0.02;            # Charge carbon, t/tCS
param n8_ss default 0.15;            # Slag, t/tCS
param n8_eafg default 0;             # Recoverable off-gas energy, GJ/tCS

# --- Scrap use and supply (shares of the metallic charge) ---
param phi0_bof      default 0.10;    # BOF scrap share 2025
param phi0_cdri     default 0.325;   # Coal-DRI scrap share 2025
param phi0_ngdri    default 0.13;    # Gas-DRI scrap share 2025
param phi_min_bof   default 0.05;    # Minimum BOF scrap share
param phi_min_cdri  default 0;       # Minimum coal-DRI scrap share
param phi_min_ngdri default 0;       # Minimum gas-DRI scrap share
param phi_min_h2dri default 0;       # Minimum H2-DRI scrap share
param phi_max_bof   default 0.25;    # Maximum BOF scrap share
param phi_max_cdri  default 0.40;    # Maximum coal-DRI scrap share
param phi_max_ngdri default 0.40;    # Maximum gas-DRI scrap share
param phi_max_h2dri default 0.40;    # Maximum H2-DRI scrap share
param blend_ramp    default 0.05;    # Maximum annual change of any scrap share
param n8_scrap_rate default 0.05;    # Scrap availability growth, 1/yr
param n8_scrap_seed default 37000000;    # Scrap available in 2025, t/yr
param n8_scrap_limit{t in T} :=      # Scrap available, t/yr
    if ord(t) = 1 then n8_scrap_seed
    else n8_scrap_limit[prev(t)] * (1 + n8_scrap_rate);

# --- Learning (0 = none, 1 = fast) ---
param theta_tech default 0;          # Electrolyser and renewable capital cost learning
param theta_grid default 0;          # Grid decarbonisation and tariff learning
param theta_ccs  default 0;          # Carbon capture learning
param grid_price_start    default 0.08;    # Electricity price 2025, $/kWh
param grid_price_end_fast default 0.063;   # Electricity price 2050 at theta_grid = 1, $/kWh
param h2elec_capex_end_slow default 800;   # Electrolyser capital cost 2050 at theta_tech = 0, $/kW
param h2elec_capex_end_fast default 159;   # Electrolyser capital cost 2050 at theta_tech = 1, $/kW
param re_capex_end_slow   default 835;     # Solar-wind capital cost 2050 at theta_tech = 0, $/kW
param re_capex_end_fast   default 400;     # Solar-wind capital cost 2050 at theta_tech = 1, $/kW
param ccs_capex_fall_slow default 0.27;    # CCS cost decline by 2050 at theta_ccs = 0
param ccs_capex_fall_fast default 0.60;    # CCS cost decline by 2050 at theta_ccs = 1

# --- Electricity supply and in-plant generation ---
param n9_eta default 0.30;           # Captive power plant efficiency on surplus process gas
param n9_whr {t in T} :=             # Share of surplus process gas fired for power
    0.33 + (0.5 - 0.33) * (t - 2025) / 25;
param n9_grid_ef_start default 0.000880;   # Purchased electricity emission factor 2025, tCO2/kWh
param n9_grid_ef_end default               # Purchased electricity emission factor 2050, tCO2/kWh
    n9_grid_ef_start * (1 - theta_grid);
param n9_grid_ef{t in T} :=          # Purchased electricity emission factor, tCO2/kWh
    max(0, n9_grid_ef_start + (n9_grid_ef_end - n9_grid_ef_start) * (t - 2025) /25);

# --- Prices and by-product credits (constant over time) ---
param ng_cost_ccoal default 200;     # Coking coal, $/t
param ng_cost_power{t in T} :=       # Electricity, $/kWh
    grid_price_start
    + theta_grid * (grid_price_end_fast - grid_price_start) * (t - 2025)/25;
param ng_cost_fineore default 65;    # Iron ore fines, $/t
param ng_cost_lime_bf  default 9.4;  # Limestone, BF grade (sinter, BF), $/t
param ng_cost_lime_bof default 40.8; # Limestone, LD grade (BOF), $/t
param ng_cost_lime_eaf default 7.0;  # Limestone, SMS grade (electric melting), $/t
param ng_cost_biochar default 300;   # Biochar, $/t
param ng_cost_lumpore default 80;    # Lump ore, $/t
param ng_cost_pcoal default 110;     # Injection coal, $/t
param ng_credit_slag default 10;     # Slag sold, $/t
param ng_cost_scrap default 400;     # Steel scrap, $/t
param ng_cost_ncoal default 98;      # Non-coking coal, $/t
param n0_credit_breeze default 55;   # Coke breeze sold, $/t
param n0_credit_tar default 430;     # Coal tar sold, $/t
param n1_cost_breeze default 85;     # Coke breeze purchased, $/t
param n5_cost_NG {t in T} default 12;    # Natural gas delivered, $/MMBtu
param ng_mmbtu_per_t := 1325 / 25.2;     # Natural gas, MMBtu/t
param n7_cost_electrode default 2500;    # Graphite electrodes (DRI-EAF), $/t
param n8_cost_electrode default 2500;    # Graphite electrodes (scrap-EAF), $/t
param n9_whr_capex default 0.03;     # In-plant generation capital cost, $/kWh generated
param n9_whr_opex default 0.003;     # In-plant generation operating cost, $/kWh generated
param carbon_tax default 0;          # Carbon tax, $/tCO2

# --- Capital costs (overnight, $ per t/yr of capacity) ---
param n0_capex default 240;          # Coke oven
param n1_capex default 180;          # Sinter plant
param ng_capex_pell default 60;      # Pellet plant (all routes)
param n2_capex default 480;          # Blast furnace
param n3_capex default 240;          # BOF
param n4_capex_coal default 400;     # Rotary kiln
param n5_capex_ng := 460;            # Gas shaft furnace
param n6_capex_h2{t in T} := n5_capex_ng;  # H2 shaft furnace
param n7_capex default 400;          # EAF including casting
param n8_capex default 400;          # Scrap-route furnace

# --- Operating costs ---
param labor_cost default 22;         # Labour, $ per t/yr of capacity
param maint_pct default 0.03;        # Maintenance, share of capital cost per yr
param other_opex default 10;         # Other operating costs, $/tCS

# --- 2025 fleet and capacity ---
param ccoal_cap {T} default 1e12;    # Coking coal available, t/yr
param cap0_bof   default 90.00e6;    # BF-BOF capacity 2025, t/yr
param cap0_cdri  default 104.10e6;   # Coal-DRI capacity 2025, t/yr
param cap0_ngdri default 12.90e6;    # Gas-DRI capacity 2025, t/yr
param cap0_h2dri default 0;          # H2-DRI capacity 2025, t/yr
param cap0_scrap default 0.75e6;     # Scrap-EAF capacity 2025, t/yr
param legacy_phaseout default 0;     # Existing fleet: 0 = runs to end of life, 1 = linear phase-out to 2050
param cap_buffer default 0.40;       # Installed capacity limit above demand, share of demand
param life_bof   default 40;         # Economic life of new BF-BOF capacity, yr
param life_cdri  default 40;         # Economic life of new coal-DRI capacity, yr
param life_ngdri default 40;         # Economic life of new gas-DRI capacity, yr
param life_h2dri default 40;         # Economic life of new H2-DRI capacity, yr
param life_scrap default 40;         # Economic life of new scrap-EAF capacity, yr
param legacy_life default 25;        # Years the existing fleet may keep running from 2025
param cap_add_common default 20e6;   # Annual limit on new capacity, all routes, t/yr
param util_min_bof   default 0.70;   # Minimum utilisation, BF-BOF
param util_min_cdri  default 0.70;   # Minimum utilisation, coal-DRI
param util_min_ngdri default 0.70;   # Minimum utilisation, gas-DRI
param util_min_h2dri default 0.70;   # Minimum utilisation, H2-DRI
param util_min_scrap default 0.60;   # Minimum utilisation, scrap-EAF
param util_max default 0.85;         # Maximum utilisation

# --- Capital recovery factor ---
param crf_bof   := real_discount_rate*(1+real_discount_rate)^life_bof  /((1+real_discount_rate)^life_bof  -1);
param crf_cdri  := real_discount_rate*(1+real_discount_rate)^life_cdri /((1+real_discount_rate)^life_cdri -1);
param crf_ngdri := real_discount_rate*(1+real_discount_rate)^life_ngdri/((1+real_discount_rate)^life_ngdri-1);
param crf_h2dri := real_discount_rate*(1+real_discount_rate)^life_h2dri/((1+real_discount_rate)^life_h2dri-1);
param crf_scrap := real_discount_rate*(1+real_discount_rate)^life_scrap/((1+real_discount_rate)^life_scrap-1);
# --- Overnight capital cost per route, $ per t/yr ---
param ocapex_bof   := n0_capex + n1_capex + ng_capex_pell + n2_capex + n3_capex;
param ocapex_cdri  := n4_capex_coal + ng_capex_pell + n7_capex;
param ocapex_ngdri := n5_capex_ng   + ng_capex_pell + n7_capex;
param ocapex_h2dri {t in T} := n6_capex_h2[t] + ng_capex_pell + n7_capex;
param ocapex_scrap := n8_capex;
# --- Annualised capital charge (sunk = 0 only) ---
param acapex_bof   := ocapex_bof   * crf_bof;
param acapex_cdri  := ocapex_cdri  * crf_cdri;
param acapex_ngdri := ocapex_ngdri * crf_ngdri;
param acapex_h2dri {t in T} := ocapex_h2dri[t] * crf_h2dri;
param acapex_scrap := ocapex_scrap * crf_scrap;
# --- Fixed operating cost per t/yr of capacity (labour + maintenance) ---
param fopex_bof   default labor_cost + maint_pct * ocapex_bof;
param fopex_cdri  default labor_cost + maint_pct * ocapex_cdri;
param fopex_ngdri default labor_cost + maint_pct * ocapex_ngdri;
param fopex_h2dri default labor_cost + maint_pct * ocapex_h2dri[first(T)];
param fopex_scrap default labor_cost + maint_pct * ocapex_scrap;
param ocapex_scrapchain default 100; # Scrap collection and processing, $ per t scrap/yr
param ocapex_coalchain default 0;    # Coal supply network, $ per t/yr
param ocapex_ngchain   default 0;    # Gas supply network, $ per t/yr
param ramp_frac default 0.15;        # H2 ramp (h2_ramp_mode = 1)
param sunk default 1;                # 1 = capital charged on builds, 0 = annualised on output

# --- Carbon capture ---
param life_ccs default 25;           # Capture plant life, yr
param crf_ccs := real_discount_rate*(1+real_discount_rate)^life_ccs/((1+real_discount_rate)^life_ccs-1);
param ccs_fom_pct default 0.05;      # Fixed O&M, share of capital cost per yr
param ccs_vopex_solvent default 2;   # Solvent make-up, $/tCO2
param ccs_ts_cost default 25;        # Transport and storage, $/tCO2
param ccs_mult_bf    default 1.0;    # Capital multiplier, BF gas stream
param ccs_mult_cdri  default 1.2;    # Capital multiplier, coal-DRI stream
param ccs_kwh_bf     default 190;    # Electricity, BF-BOF stream, kWh/tCO2
param ccs_kwh_cdri   default 300;    # Electricity, coal-DRI stream, kWh/tCO2
param ccs_steam_bf   default 3.0;    # Regeneration steam, BF-BOF stream, GJ/tCO2
param ccs_steam_cdri default 3.3;    # Regeneration steam, coal-DRI stream, GJ/tCO2
param ccs_ngdri_proc_share default 0.6;   # Gas-DRI capture-ready CO2 in the process stream, share
param ccs_kwh_ng_proc   default 110; # Electricity, gas-DRI process stream, kWh/tCO2
param ccs_kwh_ng_flue   default 300; # Electricity, gas-DRI flue stream, kWh/tCO2
param ccs_steam_ng_proc default 3.7; # Regeneration steam, gas-DRI process stream, GJ/tCO2
param ccs_steam_ng_flue default 3.6; # Regeneration steam, gas-DRI flue stream, GJ/tCO2
param ccs_mult_ng_proc  default 1.0; # Capital multiplier, gas-DRI process stream
param ccs_mult_ng_flue  default 1.3; # Capital multiplier, gas-DRI flue stream
param ccs_kwh_ngdri   := ccs_ngdri_proc_share*ccs_kwh_ng_proc   + (1-ccs_ngdri_proc_share)*ccs_kwh_ng_flue;
param ccs_steam_ngdri := ccs_ngdri_proc_share*ccs_steam_ng_proc + (1-ccs_ngdri_proc_share)*ccs_steam_ng_flue;
param ccs_mult_ngdri  := ccs_ngdri_proc_share*ccs_mult_ng_proc  + (1-ccs_ngdri_proc_share)*ccs_mult_ng_flue;
param n10_ccs_cost_start default 100;    # All-in capture, transport and storage cost 2025, $/tCO2
param ccs_ref_elec  default 0.07;    # Reference electricity price, $/kWh
param ccs_ref_steam default 5;       # Reference steam price, $/GJ
param ccs_boiler_eff_ncv default 0.89;   # Back-up gas boiler efficiency (NCV)
param ccs_boiler_eff := ccs_boiler_eff_ncv * ng_ncv_over_gcv;   # Back-up gas boiler efficiency (GCV)
param ng_gj_per_mmbtu := 1.055;      # GJ per MMBtu
param ng_co2_gj := 0.0561 * ng_ncv_over_gcv;   # Natural gas emission factor, tCO2/GJ (GCV)

# --- Emission factors, tCO2 per t of fuel or material ---
param ef_ccoal  default 2.67;        # Coking coal
param ef_pci    default 2.46;        # Injection coal
param ef_ncoal  default 2.32;        # Non-coking coal
param ef_ng     := ng_gcv_gj_per_t * ng_ncv_over_gcv * 0.0561;   # Natural gas
param ef_lime   default 0.44;        # Limestone calcination
param ef_eltrd  default 3.67;        # Graphite electrodes
param ef_breeze default 3.04;        # Purchased coke breeze
param whr_steam_eff default 0.85;    # Surplus process gas to low-pressure steam, GJ/GJ

# --- Carbon capture costs over time ---
param ocapex_ccs_2025 :=             # Capture-plant capital 2025, $ per tCO2/yr
    max( n10_ccs_cost_start
         - ccs_ts_cost - ccs_vopex_solvent
         - ccs_kwh_bf*ccs_ref_elec - ccs_steam_bf*ccs_ref_steam, 10 )
    / (crf_ccs + ccs_fom_pct);
param ccs_capex_fall := ccs_capex_fall_slow + theta_ccs*(ccs_capex_fall_fast - ccs_capex_fall_slow);   # CCS cost decline by 2050
param ccs_fac{t in T} := 1 - ccs_capex_fall*(t - 2025)/25;       # CCS cost multiplier (1 in 2025)
param ocapex_ccs {t in T} := ocapex_ccs_2025 * ccs_fac[t];       # Capture-plant capital, $ per tCO2/yr
param theta_ccs_steam default theta_ccs;   # Regeneration steam learning
param ccs_steam_fac{t in T} :=             # Regeneration steam multiplier (1 in 2025)
    1 - (ccs_capex_fall_slow + theta_ccs_steam*(ccs_capex_fall_fast - ccs_capex_fall_slow))*(t - 2025)/25;
param ccs_steam_floor default 1.5;   # Minimum regeneration steam, GJ/tCO2
param ccs_steam_bf_t   {t in T} := min(ccs_steam_bf,    max(ccs_steam_floor, ccs_steam_bf   *ccs_steam_fac[t]));
param ccs_steam_cdri_t {t in T} := min(ccs_steam_cdri,  max(ccs_steam_floor, ccs_steam_cdri *ccs_steam_fac[t]));
param ccs_steam_ngdri_t{t in T} := min(ccs_steam_ngdri, max(ccs_steam_floor, ccs_steam_ngdri*ccs_steam_fac[t]));
param fom_ccs    {t in T} := ccs_fom_pct * ocapex_ccs[t];   # Fixed O&M, $ per tCO2/yr of capacity

# --- Green hydrogen: electrolyser and dedicated solar-wind ---
param h2_kwh_per_t default 53000;    # Electrolyser electricity incl. balance of plant, kWh/t H2
param re_cf        default 0.25;     # Solar-wind capacity factor and electrolyser utilisation
param h2_opex{t in T} default 30;    # Water and labour, $/t H2
param h2_capex_mult default 1;       # Capital cost multiplier
param h2elec_capex_start default 800;    # Electrolyser capital cost 2025, $/kW
param re_capex_start default 835;        # Solar-wind capital cost 2025, $/kW
param h2elec_capex_kw{t in T} :=         # Electrolyser capital cost, $/kW
    h2elec_capex_start
    + ( (h2elec_capex_end_slow + theta_tech*(h2elec_capex_end_fast - h2elec_capex_end_slow))
        - h2elec_capex_start )*(t-2025)/25;
param life_h2elec default 15;        # Electrolyser life, yr
param crf_h2elec := real_discount_rate*(1+real_discount_rate)^life_h2elec/((1+real_discount_rate)^life_h2elec-1);
param fopex_h2elec{t in T} := 0.03 * h2elec_capex_kw[t]/(8760*re_cf/h2_kwh_per_t);  # Electrolyser fixed O&M, 3 % of capital
param re_capex_kw{t in T} :=         # Solar-wind capital cost, $/kW
    re_capex_start + ( (re_capex_end_slow + theta_tech*(re_capex_end_fast - re_capex_end_slow))
            - re_capex_start )*(t-2025)/25;
param life_re default 25;            # Renewable plant life, yr
param crf_re := real_discount_rate*(1+real_discount_rate)^life_re/((1+real_discount_rate)^life_re-1);
param fopex_h2re default 22;         # Renewables fixed O&M, $/kW/yr
param lcoh_2025_target default 5000; # Firming target: 2025 hydrogen cost, $/t H2
param h2_firm_on default 0;          # 1 = add firming capital, 0 = off
param h2_kw_per_t := h2_kwh_per_t/(8760*re_cf);   # Dedicated renewables per t H2/yr, kW
param h2_lcoh_base_2025 :=           # 2025 hydrogen cost without firming, $/t
      h2elec_capex_kw[2025]/(8760*re_cf/h2_kwh_per_t) * crf_h2elec + fopex_h2elec[2025]
    + h2_kw_per_t * (re_capex_kw[2025]*crf_re + fopex_h2re)
    + h2_opex[2025];
param h2_firm_capex{t in T} :=       # Firming capital, $ per t H2/yr
    h2_firm_on * max(lcoh_2025_target - h2_lcoh_base_2025, 0)/crf_h2elec
    * h2elec_capex_kw[t]/h2elec_capex_kw[2025];
param ocapex_h2elec{t in T} := h2_capex_mult * ( h2elec_capex_kw[t]/(8760*re_cf/h2_kwh_per_t) + h2_firm_capex[t] );   # Electrolyser capital, $ per t H2/yr
param acapex_h2elec{t in T} := ocapex_h2elec[t] * crf_h2elec;   # Annualised (sunk = 0 only)
param ocapex_h2re{t in T} := h2_capex_mult * re_capex_kw[t];    # Solar-wind capital, $/kW
param acapex_h2re{t in T} := ocapex_h2re[t] * crf_re;           # Annualised (sunk = 0 only)

# --- Electrolyser deployment limit ---
param h2_ramp_mode  default 2;       # 0 = no limit, 1 = linear, 2 = Gaussian
param H2_BIGM       := 1e10;         # Stands in for "no limit"
param h2_ref_cap    default 2000000; # Ramp scale, t H2
param h2_peak_rate  := 0.25;         # Peak additions, share of h2_ref_cap per yr
param h2_base_start := 0.00;         # Base additions 2025, share of h2_ref_cap per yr
param h2_base_end   := 0.05;         # Base additions 2050, share of h2_ref_cap per yr
param h2_gauss_sigma := 2;           # Width of the surge, yr
param h2_base{t in T} := h2_base_start + (h2_base_end - h2_base_start)*(t-2025)/25;
param h2_peak_lag   default 5;       # Years from first availability to the peak
param h2_peak_year  := ng_h2_start_year + h2_peak_lag;
param h2_bell{t in T} :=
    h2_base[t]
  + (h2_peak_rate - (h2_base_start + (h2_base_end - h2_base_start)
                                     *(h2_peak_year-2025)/25))
    * exp( -((t - h2_peak_year)^2) / (2*h2_gauss_sigma^2) );
param h2_ramp_ratchet default 1;     # 1 = hold the peak rate after the peak, 0 = let it decay
param h2_growth_ceiling{t in T} :=   # Maximum electrolyser addition, t H2/yr
    h2_ref_cap * ( if h2_ramp_ratchet = 1 and t > h2_peak_year
                   then max(h2_bell[t], h2_peak_rate)
                   else h2_bell[t] );
