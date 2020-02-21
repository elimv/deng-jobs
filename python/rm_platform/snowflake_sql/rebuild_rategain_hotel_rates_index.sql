drop index rategain.idx_h_rate_cin_cout;
drop index rategain.idx_h_rate_neighborhood_city;
drop index rategain.idx_h_rate_load;
create index concurrently idx_h_rate_cin_cout on rategain.hotel_rates(checkin_date desc, checkout_date desc);
create index concurrently idx_h_rate_neighborhood_city on rategain.hotel_rates(mega_neighborhood, city_id);
create index concurrently idx_h_rate_load on rategain.hotel_rates (load_date desc);
commit;