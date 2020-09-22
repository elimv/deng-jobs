drop index rm_platform.idx_os_target_dt_unit_id;
create index idx_os_target_dt_unit_id on rm_platform.occupancy_snapshots (target_date, unit_id);
commit;
drop index rm_platform.idx_os_snapshot;
create index idx_os_snapshot on rm_platform.occupancy_snapshots (snapshot_date desc);
commit;

