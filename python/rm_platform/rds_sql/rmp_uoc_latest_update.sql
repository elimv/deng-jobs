--backup table - drop and create
drop table rm_platform.uoc_latest_bak;
create table rm_platform.uoc_latest_bak as (select * from rm_platform.uoc_latest);
commit;

--serving table update current_date
drop table staging.uoc_latest;
create table staging.uoc_latest as select * from rm_platform.unit_occupancy_calendar where data_freshness = current_date;
commit;
delete from rm_platform.uoc_latest where data_freshness = current_date;
insert into rm_platform.uoc_latest select * from staging.uoc_latest;
commit;

--staging
truncate table staging.uoc_latest;
commit;

--only 2 dates in serving table
delete from rm_platform.uoc_latest where data_freshness < current_date - 1;
commit;