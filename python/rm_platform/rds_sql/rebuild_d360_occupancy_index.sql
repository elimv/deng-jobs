drop index demand360.idx_d360_occ_date_id;
create index idx_d360_occ_date_id on demand360.d360_occupancy (target_date desc,city_id);
commit;
drop index demand360.idx_d360_occ_load;
create index idx_d360_occ_load on demand360.d360_occupancy (load_date desc);
commit;
