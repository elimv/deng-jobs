--schema: rm_platform
create index concurrently idx_uoc_unit_date_city on rm_platform.unit_occupancy_calendar(unit_id, target_date, city_id);
create index concurrently idx_uoc_date_city on rm_platform.unit_occupancy_calendar(target_date, city_id );
create index concurrently idx_uoc_unit_building_neighborhood on rm_platform.unit_occupancy_calendar(unit_id, building_id, neighborhood_id);
create index concurrently idx_uoc_snapshot_bedroom on rm_platform.unit_occupancy_calendar (data_freshness desc, br_count);
create index concurrently idx_cua_unit_date on rm_platform.compset_unit_agg (unit_id, target_date, load_date);
create index concurrently idx_cua_load on rm_platform.compset_unit_agg (load_date desc);
create index concurrently idx_mbp_snapshot_city_prop on rm_platform.market_booking_progress (snapshot_date desc, city_id, property_size);
create index concurrently idx_hs_snapshot_city_prop on rm_platform.health_score_latest (snapshot_date desc, city_id, property_size);
create index concurrently idx_tor_snapshot_city_prop on rm_platform.target_occ_rate (target_date desc, city_id, property_size);
create index concurrently idx_rmp_airdna_cities on rm_platform.airdna_cities (sonder_city_id);
create index concurrently idx_yaoc_target_date on rm_platform.yoy_airdna_occupancy_change (target_date desc);
create index concurrently idx_yaoc_load on rm_platform.yoy_airdna_occupancy_change (load_date desc);
create index concurrently idx_os_target_dt_unit_id on rm_platform.occupancy_snapshots (target_date, unit_id);
create index concurrently idx_os_snapshot on rm_platform.occupancy_snapshots (snapshot_date);
create index concurrently idx_au_unit_id on rm_platform.active_units(unit_id);
create index concurrently idx_ch_load on rm_platform.compset_historic(load_date desc);
create index concurrently idx_ch_target_date_city_neighborhood on rm_platform.compset_historic (id, target_date desc, neighborhood);
create index concurrently idx_ch_bedroom_guest on rm_platform.compset_historic (max_guests, bedrooms);
create index concurrently idx_an_city on rm_platform.airdna_neighborhood (city);
create index concurrently idx_bp_target_date_unit on rm_platform.booking_prob (target_date desc, unit_id);

--schema: flatbook
create index concurrently idx_dp_unit_price_dt on flatbook.date_pricings (unit_id, price_dt);
create index concurrently idx_dp_load on flatbook.date_pricings (load_date desc);
create index concurrently idx_u_city_neighborhood_br on flatbook.units(city_id,neighborhood_id,br_count);
create index concurrently idx_u_id_intref_build on flatbook.units(id,internal_ref,building_id);
create index concurrently idx_u_load on flatbook.units (load_date desc);
create index concurrently idx_b_id_city on flatbook.buildings (id, city_id);
create index concurrently idx_b_load on flatbook.buildings (load_date desc);
create index concurrently idx_c on flatbook.cities (id);
create index concurrently idx_c_load on flatbook.cities (load_date desc);
create index concurrently idx_i_load on flatbook.inquiries (load_date desc);
create index concurrently idx_ih_load on flatbook.internal_holds (load_date desc);
create index concurrently idx_li_load on flatbook.lease_inquiries (load_date desc);

--schema: rategain
create index concurrently idx_h_rate_cin_cout on rategain.hotel_rates(checkin_date desc, checkout_date desc);
create index concurrently idx_h_rate_neighborhood_city on rategain.hotel_rates(mega_neighborhood, city_id);
create index concurrently idx_h_rate_load on rategain.hotel_rates (load_date desc);

--schema: demand360
create index concurrently idx_sources_source_code on demand360.sources(source_code);
create index concurrently idx_market_segment_segment_code on demand360.market_segment(segment_code);
create index concurrently idx_compset_date_handoff on demand360.compset (last_update_date,handoff_prop_id);
create index concurrently idx_compset_provider_compid on demand360.compset (provider_prop_id, comp_set_id);
create index concurrently idx_standard_date on demand360.standard (stay_date,as_of_date);
create index concurrently idx_standard_comp_code on demand360.standard (comp_set_id,source_detail_code,market_segment_detail_code);
create index concurrently idx_d360_occ_date_id on demand360.d360_occupancy (target_date desc,city_id);
create index concurrently idx_d360_occ_load on demand360.d360_occupancy (load_date desc);

--schema: utils
create index idx_util_dates on utils.dates(dt)