drop index rm_platform.idx_pr_1_city_building_bed;
drop index rm_platform.idx_pr_1_load;
create index idx_pr_1_city_building_bed on rm_platform.price_reduction_1 (city_id, building_id, br_count);
create index idx_pr_1_load on rm_platform.price_reduction_1 (load_date desc);
commit;
