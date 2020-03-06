drop index rm_platform.idx_cs_ucid_unit ;
drop index rm_platform.idx_cs_load_distance;
create index idx_cs_ucid_unit on rm_platform.competitive_set (sonder_ucid, unit_id) ;
create index idx_cs_load_distance on rm_platform.competitive_set (load_date desc, distance_miles);
commit;
