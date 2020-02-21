drop index rm_platform.idx_au_unit_id;
create index concurrently idx_au_unit_id on rm_platform.active_units(unit_id);
commit;
drop index rm_platform.idx_rmp_airdna_cities;
create index concurrently idx_rmp_airdna_cities on rm_platform.airdna_cities (sonder_city_id);
commit;