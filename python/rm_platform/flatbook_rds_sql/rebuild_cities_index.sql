drop index flatbook.idx_c;
create index idx_c on flatbook.cities (id);
commit;
drop index flatbook.idx_c_load;
create index idx_c_load on flatbook.cities (load_date desc);
commit;