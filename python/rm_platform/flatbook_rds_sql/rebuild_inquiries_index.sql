drop index flatbook.idx_i_load;
create index idx_i_load on flatbook.inquiries (load_date desc);
commit;