drop index rm_platform.idx_yaoc_target_date;
drop index rm_platform.idx_yaoc_load;
create index concurrently idx_yaoc_target_date on rm_platform.yoy_airdna_occupancy_change (target_date desc);
create index concurrently idx_yaoc_load on rm_platform.yoy_airdna_occupancy_change (load_date desc);
commit;