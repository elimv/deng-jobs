drop index flatbook.idx_b_id_city;
create index idx_b_id_city on flatbook.buildings (id, city_id);
commit;
drop index flatbook.idx_b_load;
create index idx_b_load on flatbook.buildings (load_date desc);
commit;