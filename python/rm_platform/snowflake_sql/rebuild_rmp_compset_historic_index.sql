drop index rm_platform.idx_ch_target_date_city_neighborhood;
drop index rm_platform.idx_ch_bedroom_guest;
drop index rm_platform.idx_ch_load;
create index concurrently idx_ch_load on rm_platform.compset_historic(load_date desc);
create index concurrently idx_ch_target_date_city_neighborhood on rm_platform.compset_historic (id, target_date desc, neighborhood);
create index concurrently idx_ch_bedroom_guest on rm_platform.compset_historic (max_guests, bedrooms);
commit;