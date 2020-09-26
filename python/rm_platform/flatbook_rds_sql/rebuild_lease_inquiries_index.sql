drop index flatbook.idx_li_load;
create index idx_li_load on flatbook.lease_inquiries (load_date desc);
commit;