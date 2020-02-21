drop index rm_platform.idx_ch_target_date_city_neighborhood;
drop index rm_platform.idx_ch_target_date_bedroom_guest;
create index idx_ch_target_date_city_neighborhood on rm_platform.compset_historic (target_date desc, id, neighborhood);
create index idx_ch_target_date_bedroom_guest on rm_platform.compset_historic (max_guests, bedrooms);
commit;