drop index rm_platform.idx_cc_ucid_unit ;
drop index rm_platform.idx_cc_target ;
drop index rm_platform.idx_cc_load ;
create index idx_cc_ucid_unit on rm_platform.competitive_calendars (sonder_ucid, unit_id) ;
create index idx_cc_target on rm_platform.competitive_calendars (target_date) ;
create index idx_cc_load on rm_platform.competitive_calendars (load_date desc) ;
commit;