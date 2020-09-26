drop index flatbook.idx_dp_unit_price_dt;
create index idx_dp_unit_price_dt on flatbook.date_pricings (unit_id, price_dt);
commit;
drop index flatbook.idx_dp_price_dt_unit;
create index idx_dp_price_dt_unit on flatbook.date_pricings (price_dt, unit_id);
commit;
drop index flatbook.idx_dp_load;
create index idx_dp_load on flatbook.date_pricings (load_date desc);
commit;