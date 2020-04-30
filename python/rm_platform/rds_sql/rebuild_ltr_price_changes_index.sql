drop index rm_platform.idx_sslpc_city_building_bed;
drop index rm_platform.idx_sslpc_load;
create index idx_sslpc_city_building_bed on rm_platform.small_segment_ltr_price_changes (city_id, building_id, br_count);
create index idx_sslpc_load on rm_platform.small_segment_ltr_price_changes (load_date desc);
commit;