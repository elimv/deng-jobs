drop index rm_platform.idx_peei_target_snapshot_unit;
create index idx_peei_target_snapshot_unit on rm_platform.price_elasticity_experiment_input (snapshot_date asc, target_date asc, unit_id);
commit;