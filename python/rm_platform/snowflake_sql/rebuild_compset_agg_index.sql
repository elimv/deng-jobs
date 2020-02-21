drop index rm_platform.idx_cua_unit_date;
create index idx_cua_unit_date on rm_platform.compset_unit_agg (unit_id, target_date, load_date);
commit;