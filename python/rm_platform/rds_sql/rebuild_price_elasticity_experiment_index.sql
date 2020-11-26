drop index rm_platform.idx_pee_snapshot_city;
create index idx_pee_snapshot_city on rm_platform.price_elasticity_experiment (snapshot_date asc, city_id);
commit;
drop index rm_platform.idx_pee_target_bedroom;
create index idx_pee_target_bedroom on rm_platform.price_elasticity_experiment (target_date asc, bedroom_count);
commit;
