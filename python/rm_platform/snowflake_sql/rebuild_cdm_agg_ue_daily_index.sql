drop table rm_platform.cdm_agg_ue_daily_bak;
alter table rm_platform.cdm_agg_ue_daily rename to cdm_agg_ue_daily_bak;
commit;
alter table staging.stg_cdm_agg_ue_daily set schema rm_platform;
commit;
alter table rm_platform.stg_cdm_agg_ue_daily rename to cdm_agg_ue_daily;
commit;
create table staging.stg_cdm_agg_ue_daily as (select * from staging.cdm_agg_ue_daily where 1=0) ;
commit;

drop index rm_platform.idx_rmpcaud_unit_date;
create index idx_rmpcaud_unit_date on rm_platform.cdm_agg_ue_daily(unit_id, date);
commit;
