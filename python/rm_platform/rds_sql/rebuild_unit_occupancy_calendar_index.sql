delete from rm_platform.unit_occupancy_calendar where data_freshness is null;
commit;
drop index rm_platform.idx_uoc_snapshot_bedroom;
create index idx_uoc_snapshot_bedroom on rm_platform.unit_occupancy_calendar (data_freshness desc, br_count);
commit;
drop index rm_platform.idx_uoc_unit_date_city;
create index idx_uoc_unit_date_city on rm_platform.unit_occupancy_calendar(unit_id, target_date, city_id);
commit;
drop index rm_platform.idx_uoc_unit_building_neighborhood;
create index idx_uoc_unit_building_neighborhood on rm_platform.unit_occupancy_calendar(unit_id, building_id, neighborhood_id);
commit;

