--backup table - drop and create
drop table rm_platform.uoc_latest_bak;
create table rm_platform.uoc_latest_bak as
(select * from rm_platform.unit_occupancy_calendar
where data_freshness = (select max(data_freshness) from rm_platform.unit_occupancy_calendar));
commit;

--serving table drop and recreate
drop table rm_platform.uoc_latest;
create table rm_platform.uoc_latest as
(select * from rm_platform.uoc_latest_bak);
commit;

--build index for serving table
create index idx_uocl_snapshot_bedroom on rm_platform.uoc_latest (br_count,data_freshness desc);
commit;
create index idx_uocl_unit_date_city on rm_platform.uoc_latest (unit_id, target_date, city_id);
commit;
create index idx_uocl_unit_building_neighborhood on rm_platform.uoc_latest (unit_id, building_id, neighborhood_id);
commit;
