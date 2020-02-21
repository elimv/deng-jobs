drop index rm_platform.idx_yaoc_target_date;
create index idx_yaoc_target_date on rm_platform.yoy_airdna_occupancy_change (target_date desc);
commit;