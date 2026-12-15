# --- Capacity added in year t ---
var build_bof   {T} >= 0;
var build_cdri  {T} >= 0;
var build_ngdri {T} >= 0;
var build_h2dri {T} >= 0;
var build_scrap {T} >= 0;

# --- Surviving 2025 fleet ---
var legacy_bof   {T} >= 0;
var legacy_cdri  {T} >= 0;
var legacy_ngdri {T} >= 0;
var legacy_h2dri {T} >= 0;
var legacy_scrap {T} >= 0;

# --- Installed capacity ---
var cap_bof   {T} >= 0;
var cap_cdri  {T} >= 0;
var cap_ngdri {T} >= 0;
var cap_h2dri {T} >= 0;
var cap_scrap {T} >= 0;

# --- Annual cost pieces ---
var capex_cost   {T} >= 0;   # Overnight capital cost on this year's builds
var fixopex_cost {T} >= 0;   # Fixed operating cost on installed capacity

# --- Supply chains ---
var scrapchain_cap   {T} >= 0;   # Scrap-handling capacity, t scrap/yr
var build_scrapchain {T} >= 0;   # Capacity added this year, t scrap/yr
var coalchain_cap    {T} >= 0;   # Coal supply capacity, t coal/yr
var build_coalchain  {T} >= 0;
var ngchain_cap      {T} >= 0;   # Natural-gas supply capacity, t NG/yr
var build_ngchain    {T} >= 0;

# --- Green-H2 variables ---
var build_h2elec {T} >= 0;   # Electrolyser capacity added, t H2/yr
var cap_h2elec   {T} >= 0;   # Installed electrolyser capacity, t H2/yr
var build_h2re   {T} >= 0;   # Dedicated renewable capacity added, kW
var cap_h2re     {T} >= 0;   # Installed dedicated renewable capacity, kW

# --- Installed capacity = surviving fleet + builds within their life ---
s.t. cap_def_bof{t in T}:
    cap_bof[t] = legacy_bof[t]
      + sum{j in T: ord(j) <= ord(t) and ord(j) >= ord(t)-life_bof+1}   build_bof[j];
s.t. cap_def_cdri{t in T}:
    cap_cdri[t] = legacy_cdri[t]
      + sum{j in T: ord(j) <= ord(t) and ord(j) >= ord(t)-life_cdri+1}  build_cdri[j];
s.t. cap_def_ngdri{t in T}:
    cap_ngdri[t] = legacy_ngdri[t]
      + sum{j in T: ord(j) <= ord(t) and ord(j) >= ord(t)-life_ngdri+1} build_ngdri[j];
s.t. cap_def_h2dri{t in T}:
    cap_h2dri[t] = legacy_h2dri[t]
      + sum{j in T: ord(j) <= ord(t) and ord(j) >= ord(t)-life_h2dri+1} build_h2dri[j];
s.t. cap_def_scrap{t in T}:
    cap_scrap[t] = legacy_scrap[t]
      + sum{j in T: ord(j) <= ord(t) and ord(j) >= ord(t)-life_scrap+1} build_scrap[j];

# --- Retirement of the 2025 fleet (legacy_phaseout: 0 = end of life, 1 = linear phase-out to 2050) ---

s.t. legacy_ceil_bof  {t in T}: legacy_bof[t]   <= cap0_bof   *
    (if legacy_phaseout = 1 then (2050 - t)/25 else (if t <= 2025 + legacy_life then 1 else 0));
s.t. legacy_ceil_cdri {t in T}: legacy_cdri[t]  <= cap0_cdri  *
    (if legacy_phaseout = 1 then (2050 - t)/25 else (if t <= 2025 + legacy_life then 1 else 0));
s.t. legacy_ceil_ngdri{t in T}: legacy_ngdri[t] <= cap0_ngdri *
    (if legacy_phaseout = 1 then (2050 - t)/25 else (if t <= 2025 + legacy_life then 1 else 0));
s.t. legacy_ceil_h2dri{t in T}: legacy_h2dri[t] <= cap0_h2dri *
    (if legacy_phaseout = 1 then (2050 - t)/25 else (if t <= 2025 + legacy_life then 1 else 0));
s.t. legacy_ceil_scrap{t in T}: legacy_scrap[t] <= cap0_scrap *
    (if legacy_phaseout = 1 then (2050 - t)/25 else (if t <= 2025 + legacy_life then 1 else 0));

s.t. legacy_noninc_bof  {t in T: ord(t)>1}: legacy_bof[t]   <= legacy_bof[prev(t)];
s.t. legacy_noninc_cdri {t in T: ord(t)>1}: legacy_cdri[t]  <= legacy_cdri[prev(t)];
s.t. legacy_noninc_ngdri{t in T: ord(t)>1}: legacy_ngdri[t] <= legacy_ngdri[prev(t)];
s.t. legacy_noninc_h2dri{t in T: ord(t)>1}: legacy_h2dri[t] <= legacy_h2dri[prev(t)];
s.t. legacy_noninc_scrap{t in T: ord(t)>1}: legacy_scrap[t] <= legacy_scrap[prev(t)];

# --- 2025 capacity ---
s.t. legacy_init_bof:   legacy_bof[first(T)]   = cap0_bof;
s.t. legacy_init_cdri:  legacy_cdri[first(T)]  = cap0_cdri;
s.t. legacy_init_ngdri: legacy_ngdri[first(T)] = cap0_ngdri;
s.t. legacy_init_h2dri: legacy_h2dri[first(T)] = cap0_h2dri;
s.t. legacy_init_scrap: legacy_scrap[first(T)] = cap0_scrap;

# --- Capacity limit: total capacity <= (1 + cap_buffer) x demand ---
s.t. cap_envelope{t in T}:
    cap_bof[t] + cap_cdri[t] + cap_ngdri[t] + cap_h2dri[t] + cap_scrap[t]
        <= (1 + cap_buffer) * dem[t];

# --- Production limit: output <= util_max x capacity ---
s.t. cap_lim_bof  {t in T}: steel_bof[t]       <= (if h2_ramp_mode = 0 then 1 else util_max) * cap_bof[t];
s.t. cap_lim_cdri {t in T}: coaldri_output[t]  <= (if h2_ramp_mode = 0 then 1 else util_max) * cap_cdri[t];
s.t. cap_lim_ngdri{t in T}: ngdri_output[t]    <= (if h2_ramp_mode = 0 then 1 else util_max) * cap_ngdri[t];
s.t. cap_lim_h2dri{t in T}: h2dri_output[t]    <= (if h2_ramp_mode = 0 then 1 else util_max) * cap_h2dri[t];
s.t. cap_lim_scrap{t in T}: steel_scrap_eaf[t] <= (if h2_ramp_mode = 0 then 1 else util_max) * cap_scrap[t];

# --- Annual build limit shared by all routes (cap_add_common) ---
s.t. cap_add_total{t in T: t > first(T)}:
    build_bof[t] + build_cdri[t] + build_ngdri[t] + build_scrap[t] + build_h2dri[t]
        <= (if h2_ramp_mode = 0 then H2_BIGM else cap_add_common);

# --- No new builds in 2025 ---
s.t. cap_add_bof0:   build_bof[first(T)]   = 0;
s.t. cap_add_cdri0:  build_cdri[first(T)]  = 0;
s.t. cap_add_ngdri0: build_ngdri[first(T)] = 0;
s.t. cap_add_scrap0: build_scrap[first(T)] = 0;

# --- No H2-DRI builds before the start year ---
s.t. cap_add_h2dri0{t in T: t < ng_h2_start_year}: build_h2dri[t] = 0;

# --- Minimum utilisation ---
s.t. min_util_bof  {t in T: t > first(T)}: steel_bof[t]       >= (if h2_ramp_mode = 0 then 0 else util_min_bof)   * cap_bof[t];
s.t. min_util_cdri {t in T: t > first(T)}: coaldri_output[t]  >= (if h2_ramp_mode = 0 then 0 else util_min_cdri)  * cap_cdri[t];
s.t. min_util_ngdri{t in T: t > first(T)}: ngdri_output[t]    >= (if h2_ramp_mode = 0 then 0 else util_min_ngdri) * cap_ngdri[t];
s.t. min_util_h2dri{t in T: t > first(T)}: h2dri_output[t]    >= (if h2_ramp_mode = 0 then 0 else util_min_h2dri) * cap_h2dri[t];
s.t. min_util_scrap{t in T: t > first(T)}: steel_scrap_eaf[t] >= (if h2_ramp_mode = 0 then 0 else util_min_scrap) * cap_scrap[t];

# --- Scrap supply chain ---
s.t. scrapchain_legacy{t in T: ord(t) = 1}:
    scrapchain_cap[t] = bof_scrap_in[t] + eaf_scrap_in[t] + scrap_eaf_scrap_in[t];
s.t. scrapchain_cover{t in T: ord(t) > 1}:
    scrapchain_cap[t] >= bof_scrap_in[t] + eaf_scrap_in[t] + scrap_eaf_scrap_in[t];
s.t. scrapchain_mono{t in T: ord(t) > 1}:
    scrapchain_cap[t] >= scrapchain_cap[prev(t)];
s.t. scrapchain_build_def{t in T: ord(t) > 1}:
    build_scrapchain[t] >= scrapchain_cap[t] - scrapchain_cap[prev(t)];

# --- Coal supply chain ---
s.t. coalchain_legacy{t in T: ord(t) = 1}:
    coalchain_cap[t] = coking_coal_in[t] + bf_coalpci_in[t] + coaldri_coal_in[t]
                     + eaf_coal_in[t] + scrap_eaf_coal_in[t];
s.t. coalchain_cover{t in T: ord(t) > 1}:
    coalchain_cap[t] >= coking_coal_in[t] + bf_coalpci_in[t] + coaldri_coal_in[t]
                      + eaf_coal_in[t] + scrap_eaf_coal_in[t];
s.t. coalchain_mono{t in T: ord(t) > 1}:
    coalchain_cap[t] >= coalchain_cap[prev(t)];
s.t. coalchain_build_def{t in T: ord(t) > 1}:
    build_coalchain[t] >= coalchain_cap[t] - coalchain_cap[prev(t)];

# --- Natural-gas supply chain ---
s.t. ngchain_legacy{t in T: ord(t) = 1}:
    ngchain_cap[t] = ngdri_ng_in[t];
s.t. ngchain_cover{t in T: ord(t) > 1}:
    ngchain_cap[t] >= ngdri_ng_in[t];
s.t. ngchain_mono{t in T: ord(t) > 1}:
    ngchain_cap[t] >= ngchain_cap[prev(t)];
s.t. ngchain_build_def{t in T: ord(t) > 1}:
    build_ngchain[t] >= ngchain_cap[t] - ngchain_cap[prev(t)];

# --- Capital cost ---
s.t. capex_cost_def{t in T}:
    capex_cost[t] =
      sunk * (   ocapex_bof      * build_bof[t]
               + ocapex_cdri     * build_cdri[t]
               + ocapex_ngdri    * build_ngdri[t]
               + ocapex_h2dri[t] * build_h2dri[t]
               + ocapex_scrap    * build_scrap[t]
               + ocapex_scrapchain * build_scrapchain[t]
               + ocapex_coalchain * build_coalchain[t]
               + ocapex_ngchain   * build_ngchain[t]
               + ocapex_h2elec[t] * build_h2elec[t]
               + ocapex_h2re[t]   * build_h2re[t] )
    + (1-sunk) * ( acapex_bof    * steel_bof[t]
               + acapex_cdri     * coaldri_output[t]
               + acapex_ngdri    * ngdri_output[t]
               + acapex_h2dri[t] * h2dri_output[t]
               + acapex_scrap    * steel_scrap_eaf[t]
               + acapex_h2elec[t] * h2dri_h2_in[t]
               + acapex_h2re[t]   * h2dri_h2_in[t] * h2_kwh_per_t/(8760*re_cf) );

# --- Fixed operating cost ---
s.t. fixopex_cost_def{t in T}:
    fixopex_cost[t] =
      sunk * (   fopex_bof   * cap_bof[t]
               + fopex_cdri  * cap_cdri[t]
               + fopex_ngdri * cap_ngdri[t]
               + fopex_h2dri * cap_h2dri[t]
               + fopex_scrap * cap_scrap[t]
               + fopex_h2elec[t] * cap_h2elec[t]
               + fopex_h2re   * cap_h2re[t] )
    + (1-sunk) * ( fopex_bof   * steel_bof[t]
               + fopex_cdri  * coaldri_output[t]
               + fopex_ngdri * ngdri_output[t]
               + fopex_h2dri * h2dri_output[t]
               + fopex_scrap * steel_scrap_eaf[t]
               + fopex_h2elec[t] * h2dri_h2_in[t]
               + fopex_h2re   * h2dri_h2_in[t] * h2_kwh_per_t/(8760*re_cf) );

# --- CCS capacity ---
var build_ccs_bf   {T} >= 0;
var build_ccs_cdri {T} >= 0;
var build_ccs_ngdri{T} >= 0;
var ccs_cap_bf     {T} >= 0;
var ccs_cap_cdri   {T} >= 0;
var ccs_cap_ngdri  {T} >= 0;

s.t. ccs_cap_def_bf{t in T}:
    ccs_cap_bf[t]    = sum{j in T: ord(j)<=ord(t) and ord(j)>=ord(t)-life_ccs+1} build_ccs_bf[j];
s.t. ccs_cap_def_cdri{t in T}:
    ccs_cap_cdri[t]  = sum{j in T: ord(j)<=ord(t) and ord(j)>=ord(t)-life_ccs+1} build_ccs_cdri[j];
s.t. ccs_cap_def_ngdri{t in T}:
    ccs_cap_ngdri[t] = sum{j in T: ord(j)<=ord(t) and ord(j)>=ord(t)-life_ccs+1} build_ccs_ngdri[j];

s.t. ccs_caplim_bf{t in T}:    ccs_bf[t]    <= ccs_cap_bf[t];
s.t. ccs_caplim_cdri{t in T}:  ccs_cdri[t]  <= ccs_cap_cdri[t];
s.t. ccs_caplim_ngdri{t in T}: ccs_ngdri[t] <= ccs_cap_ngdri[t];

# --- Green-H2 capacity ---
s.t. cap_def_h2elec{t in T}:
    cap_h2elec[t] = sum{j in T: ord(j)<=ord(t) and ord(j)>=ord(t)-life_h2elec+1} build_h2elec[j];
s.t. cap_def_h2re{t in T}:
    cap_h2re[t]   = sum{j in T: ord(j)<=ord(t) and ord(j)>=ord(t)-life_re+1}     build_h2re[j];

# --- No electrolyser or renewables before the start year ---
s.t. h2elec_predebut{t in T: t < ng_h2_start_year}: cap_h2elec[t] = 0;
s.t. h2re_predebut  {t in T: t < ng_h2_start_year}: cap_h2re[t]   = 0;

s.t. h2elec_cover{t in T}:
    h2dri_h2_in[t] <= cap_h2elec[t];
s.t. h2re_cover{t in T}:
    h2_kwh_per_t * h2dri_h2_in[t] <= cap_h2re[t] * 8760 * re_cf;

# --- Electrolyser deployment limit (net additions; ceiling in definitions.mod) ---
s.t. h2elec_growth{t in T: t > first(T)}:
    cap_h2elec[t] - cap_h2elec[prev(t)] <=
        ( if   h2_ramp_mode = 0 then H2_BIGM
          else if h2_ramp_mode = 1 then ramp_frac * H2_cap
          else h2_growth_ceiling[t] );

s.t. h2elec_first{t in T: t = first(T)}:
    cap_h2elec[t] <=
        ( if   h2_ramp_mode = 0 then H2_BIGM
          else if h2_ramp_mode = 1 then ramp_frac * H2_cap
          else h2_growth_ceiling[t] );

# --- End-of-horizon salvage credit (unused plant life after 2050, straight-line, discounted to the build year) ---
param salv_frac{j in T, L in 1..100} :=
    max(0, j + L - 1 - last(T)) / L * (1 + real_discount_rate)^(-(last(T) + 1 - j));

var salvage_credit{T} >= 0;
s.t. salvage_credit_def{t in T}:
    salvage_credit[t] = sunk * (
        ocapex_bof      * build_bof[t]   * salv_frac[t, life_bof]
      + ocapex_cdri     * build_cdri[t]  * salv_frac[t, life_cdri]
      + ocapex_ngdri    * build_ngdri[t] * salv_frac[t, life_ngdri]
      + ocapex_h2dri[t] * build_h2dri[t] * salv_frac[t, life_h2dri]
      + ocapex_scrap    * build_scrap[t] * salv_frac[t, life_scrap]
      + ocapex_h2elec[t]* build_h2elec[t]* salv_frac[t, life_h2elec]
      + ocapex_h2re[t]  * build_h2re[t]  * salv_frac[t, life_re]
      + ocapex_ccs[t] * salv_frac[t, life_ccs]
          * (ccs_mult_bf*build_ccs_bf[t] + ccs_mult_cdri*build_ccs_cdri[t]
             + ccs_mult_ngdri*build_ccs_ngdri[t]) );
