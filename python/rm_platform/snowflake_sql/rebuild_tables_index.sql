drop index rm_platform.idx_an_city;
create index concurrently idx_an_city on rm_platform.airdna_neighborhood (city);
commit;
drop index rm_platform.idx_hs_snapshot_city_prop;
create index concurrently idx_hs_snapshot_city_prop on rm_platform.health_score_latest (snapshot_date desc, city_id, property_size);
commit;
drop index rm_platform.idx_tor_snapshot_city_prop;
create index concurrently idx_tor_snapshot_city_prop on rm_platform.target_occ_rate (target_date desc, city_id, property_size);
commit;
