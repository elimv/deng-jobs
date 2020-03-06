drop index rm_platform.idx_cs_ucid_unit ;
drop index rm_platform.idx_cs_load_unit_distance;
create index idx_cs_ucid_unit on rm_platform.competitive_set (sonder_ucid, unit_id) ;
create index idx_cs_load_unit_distance on rm_platform.competitive_set (load_date desc, unit_id, distance_miles);
commit;
