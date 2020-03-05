drop index rm_platform.idx_cs_load ;
drop index rm_platform.idx_cs_ucid_unit ;
drop index rm_platform.idx_cs_distance ;
create index idx_cs_load on rm_platform.competitive_set (load_date desc) ;
create index idx_cs_ucid_unit on rm_platform.competitive_set (sonder_ucid, unit_id) ;
create index idx_cs_distance on rm_platform.competitive_set (distance_miles) ;
commit;