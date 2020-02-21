drop index rm_platform.idx_cua_unit_date;
drop index rm_platform.idx_cua_load;
create index concurrently idx_cua_unit_date on rm_platform.compset_unit_agg (unit_id, target_date, load_date);
create index concurrently idx_cua_load on rm_platform.compset_unit_agg (load_date desc);
commit;