--build index for serving table
drop index rm_platform.idx_uocl_snapshot_bedroom;
create index idx_uocl_snapshot_bedroom on rm_platform.uoc_latest (br_count,data_freshness desc);
commit;
drop index rm_platform.idx_uocl_unit_date_city;
create index idx_uocl_unit_date_city on rm_platform.uoc_latest (unit_id, target_date, city_id);
commit;
drop index rm_platform.idx_uocl_unit_building_neighborhood;
create index idx_uocl_unit_building_neighborhood on rm_platform.uoc_latest (unit_id, building_id, neighborhood_id);
commit;
