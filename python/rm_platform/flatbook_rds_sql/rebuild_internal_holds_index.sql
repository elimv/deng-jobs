drop index flatbook.idx_ih_load;
create index idx_ih_load on flatbook.internal_holds (load_date desc);
commit;