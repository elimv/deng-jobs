drop index rategain.idx_h_rate_cin_cout;
drop index rategain.idx_h_rate_neighborhood_city;
create index idx_h_rate_cin_cout on rategain.hotel_rates(checkin_date desc, checkout_date desc);
create index idx_h_rate_neighborhood_city on rategain.hotel_rates(mega_neighborhood, city_id);
commit;