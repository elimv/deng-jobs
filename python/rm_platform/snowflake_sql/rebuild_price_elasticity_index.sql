drop index rm_platform.idx_peei_target_snapshot_unit;
create index idx_peei_target_snapshot_unit on rm_platform.price_elasticity_experiment_input (snapshot_date asc, target_date asc, unit_id);
commit;
drop index rm_platform.idx_yec_create_target_unit;
create index idx_yec_create_target_unit on rm_platform.yesterday_elasticity_changes (created_date asc, target_date asc, unit_id);
commit;