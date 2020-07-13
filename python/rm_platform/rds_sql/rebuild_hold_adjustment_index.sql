drop index rm_platform.idx_ha_city_building_bed;
drop index rm_platform.idx_ha_load_unit;
create index idx_ha_city_building_bed on rm_platform.hold_adjustment (city_id, building_id, br_count);
create index idx_ha_load_unit on rm_platform.hold_adjustment (load_date desc, internal_ref);
commit;
