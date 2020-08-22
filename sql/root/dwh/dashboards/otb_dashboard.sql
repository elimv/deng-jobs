/*creating the pre-covid target booking curves*/
with precovid_booking_curve as (
  select bp.city
  ,bp.city_id
  ,case when bp.property_size = '4+' then 4 else bp.property_size end as property_size
  ,bp.target_date
  ,bp.snapshot_date
  ,datediff(day, bp.snapshot_date, bp.target_date) as dba
  ,bp.booking_pct as target_occ_progress
  ,ot.occ_rate as target_occ
  ,bp.booking_pct * ot.occ_rate as td_bc
  from rm_platform.rm_platform.market_booking_progress as bp
  left join (select city_id, property_size, target_date, report_date, max(occ_rate) as occ_rate from (select *, max(report_date) over (partition by city, property_size, target_date) as max_report_date
              from rm_platform.rm_platform.target_occ_rate_archived where report_date <= target_date)
              where report_date = max_report_date
             group by 1,2,3,4) ot on bp.city_id = ot.city_id and bp.property_size = ot.property_size and bp.target_date = ot.target_date
  where 1=1
  and bp.property_size in ('0', '1', '2', '3', '4+')
)


/*creating the covid booking curves*/
, covid_booking_curve as (
  select b.snapshot_date
  ,b.load_date
  ,b.target_date
  ,datediff(day, b.snapshot_date, b.target_date) as dba
  ,b.city
  ,b.city_id
  ,o.property_size as br_count
  ,o.occ_rate
  ,(o.occ_rate + sqrt(abs(100 * y.yoy_percent_change)) / 100) as occ_rate_adj
  ,(o.occ_rate + sqrt(abs(100 * y.yoy_percent_change)) / 100) * b.booking_pct as td_bc
  from rm_platform.rds_sync.covid_booking_progress as b
  left join rm_platform.rm_platform.target_occ_rate as o on b.city = o.city and b.target_date = o.target_date and b.property_size = o.property_size
  left join rm_platform.rm_platform.yoy_airdna_occupancy_change y on o.city = y.city and o.target_date = y.target_date and o.property_size = y.bedroom_count
  where 1=1
  and o.property_size in ('0','1','2','3','4')
  and b.load_date = least(b.snapshot_date,(select max(load_date) from rm_platform.rds_sync.covid_booking_progress))
  and abs(datediff('day', current_date, b.target_date)) <= 90
)


/*creating airbnb comp dataset*/
, airdna_market_data as (
  select a.*
  , case when a.market = 'washington' then 'Washington D.C.'
      when a.market = 'sanfrancisco' then 'San Francisco'
      when a.market = 'sandiego' then 'San Diego'
      when a.market = 'sanantonio' then 'San Antonio'
      when a.market = 'newyork' then 'New York City'
      when a.market = 'neworleans' then 'New Orleans'
      when a.market = 'mexicocity' then 'Mexico City'
      else initcap(a.market) end as city
  ,a.target_date - a.dba as snapshot_date
  ,b.target_date as target_date_yoy
  ,b.nights_booked as nights_booked_yoy
  ,b.nights_available as nights_available_yoy
  ,b.booked_adr as booked_adr_yoy
  ,b.unbooked_adr as unbooked_adr_yoy
  from dwh.demand_ds.market_metrics_dba_br as a
  left join dwh.demand_ds.market_metrics_dba_br as b on a.market = b.market and a.bedrooms = b.bedrooms and a.dba = b.dba and a.target_date - 364 = b.target_date
)

, cdm_dim_unit as (
    select *,
      case when bedroom_count >= 4 then 4 else bedroom_count end as prop_size_join,
      case when bedroom_count >= 4 then 3 else bedroom_count end as br_count_join
    from prod_repl.core_data_models.dim_unit
)

/*pulling Sonder stats by unit-date-snapshot, and joining in comp data*/
, query as (
  select
  /*date info*/
  stay_dates.date as stay_date
  ,dayname(stay_dates.date) as stay_date_dow
  ,snapshot_dates.date as snapshot_date
  ,stay_dates.unit_id as unit_id
  ,cdm.date_status
  ,cdm.date_status_derived
  /*inquiry info*/
  ,cdm.date_status_id
  ,cdm.table_source
  ,case when cdm.date_status = 'booked' then fi.booked_at::date else null end as booked_at
  ,case when cdm.date_status = 'booked' then fi.check_in_dt::date else null end as check_in_dt
  ,case when cdm.date_status = 'booked' then fi.check_out_dt::date else null end as check_out_dt
  ,case when cdm.date_status = 'booked' then greatest(0, fi.check_in_dt - fi.booked_at::date) else null end as dba
  ,case when cdm.date_status = 'booked' then greatest(0, stay_date - fi.booked_at::date) else null end as dbs //this is what is called "DBA" in the dashboard
  ,case when cdm.date_status = 'booked' then greatest(0, fi.check_out_dt - fi.check_in_dt) else null end as los
  ,case when cdm.table_source = 'lease_inquiries' then 'Lease' when cdm.table_source = 'inquiries' then fi.rental_site_name else null end as channel
  /*availability*/
  ,case when sum(case when cdm.date_status_derived in ('internal_hold') then 1 else 0 end) over (partition by cdm.date, du.building_ref) >=3 and
    sum(case when cdm.date_status_derived in ('internal_hold') then 1 else 0 end) over (partition by cdm.date, du.building_ref) = sum(1) over (partition by cdm.date, du.building_ref)
    then 1 else 0 end as closure_flag
  ,case when cdm.date_status in ('booked', 'available') then 1 else 0 end as bookable_soft
  ,case when cdm.date_status in ('booked', 'available','Employee', 'Partner', 'internal_hold')
    and (ih.ih_category is null or ih.ih_category not in ('Onboarding/Offboarding/Refresh')) and closure_flag = 0 then 1 else 0 end as bookable_hard
  /*price*/
  ,case when (cdm.date_status_derived = ('st_available')) then coalesce(phn.price, ph.price) else null end as unbooked_ben_price
  /*room nights*/
  ,case when cdm.date_status_derived = 'st_booked' then 1 else 0 end as st_booked_days
  ,case when cdm.date_status_derived = 'lt_booked' then 1 else 0 end as lt_booked_days
  ,st_booked_days + lt_booked_days as total_booked_days
  ,case when cdm.date_status_derived = 'st_booked' and stay_date = fi.check_out_dt::date - 1 then 1 else 0 end as str_checkouts
  ,case when cdm.date_status_derived = 'lt_booked' and stay_date = fi.check_out_dt::date - 1 then 1 else 0 end as ltr_checkouts
  ,str_checkouts + ltr_checkouts as total_checkouts
  /*revenue*/
  ,cdm.str_total
  ,cdm.ltr_total
  ,cdm.total_rev
  ,cdm.str_room
  ,cdm.ltr_room
  ,cdm.room_rev
  ,cdm.str_base + cdm.str_channel_commission as str_rate
  ,cdm.ltr_base + cdm.ltr_channel_commission as ltr_rate
  ,str_rate + ltr_rate as rate_rev
  ,cdm.str_base
  ,cdm.ltr_base
  ,cdm.str_base + cdm.ltr_base as base_rev
  /*booking production*/
  ,st_booked_days - lead(st_booked_days, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_st_booked_days
  ,cdm.str_total - lead(cdm.str_total, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_str_total
  ,cdm.str_room - lead(cdm.str_room, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_str_room
  ,str_rate - lead(str_rate, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_str_rate
  ,cdm.str_base - lead(cdm.str_base, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_str_base

  ,lt_booked_days - lead(lt_booked_days, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_lt_booked_days
  ,cdm.ltr_total - lead(cdm.ltr_total, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_ltr_total
  ,cdm.ltr_room - lead(cdm.ltr_room, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_ltr_room
  ,ltr_rate - lead(ltr_rate, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_ltr_rate
  ,cdm.ltr_base - lead(cdm.ltr_base, -1, 0) over (partition by cdm.unit_id, cdm.date order by cdm.snapshot_date) as booked_ltr_base

  ,booked_st_booked_days + booked_lt_booked_days as booked_total_booked_days
  ,booked_str_total + booked_ltr_total as booked_total_rev
  ,booked_str_room + booked_ltr_room as booked_room_rev
  ,booked_str_rate + booked_ltr_rate as booked_rate_rev
  ,booked_str_base + booked_ltr_base as booked_base_rev
  ,case when booked_total_booked_days = 1 then dbs else null end as booked_dba
  /*booking curve*/
  ,tdbc.target_occ_progress
  ,tdbc.target_occ
  ,tdbc.td_bc
  ,cbc.td_bc as covid_bc
  ,cbc.occ_rate as covid_occ_rate
  ,cbc.occ_rate_adj as covid_occ_rate_adj
  /*AirDNA comp data*/
  ,amd.nights_booked as booked_days_airdna
  ,amd.nights_available as available_days_airdna
  ,amd.booked_adr as booked_adr_airdna
  ,amd.unbooked_adr as unbooked_adr_airdna
  ,amd.nights_booked_yoy as booked_days_airdna_yoy
  ,amd.nights_available_yoy as available_days_airdna_yoy
  ,amd.booked_adr_yoy as booked_adr_airdna_yoy
  ,amd.unbooked_adr_yoy as unbooked_adr_airdna_yoy
  from (select unit_id, date from prod_repl.core_data_models.agg_unit_economics_daily
      where date between '2019-01-01' and current_date + 180 and coalesce(date_status,'not available') <> 'not available') as stay_dates
  left join prod_repl.flatbook.dates as snapshot_dates on stay_dates.date between snapshot_dates.date and snapshot_dates.date + 180
  left join cdm_dim_unit as du on stay_dates.unit_id = du.id
  left join prod_repl.cdm_snapshots.agg_unit_economics_daily_snapshots as cdm on stay_dates.date = cdm.date and stay_dates.unit_id = cdm.unit_id and snapshot_dates.date = cdm.snapshot_date
  left join precovid_booking_curve as tdbc on stay_dates.date = tdbc.target_date and du.city_id = tdbc.city_id and snapshot_dates.date = tdbc.snapshot_date and du.prop_size_join = tdbc.property_size
  left join covid_booking_curve as cbc on stay_dates.date = cbc.target_date and du.city_id = cbc.city_id and snapshot_dates.date = cbc.snapshot_date and du.br_count_join = cbc.br_count
  left join prod_repl.core_data_models.fact_inquiry as fi on cdm.date_status_id = fi.inquiry_id and cdm.table_source = fi.table_source
  left join prod_repl.dashboards.internal_holds as ih on ih.id = cdm.date_status_id and cdm.date_status = 'internal_hold'
  left join prod_repl.dashboards.price_histories as ph on stay_dates.unit_id = ph.unit_id and stay_dates.date = ph.price_dt and snapshot_dates.date = ph.recorded_date
  left join prod_repl.dashboards.price_histories_new as phn on stay_dates.unit_id = phn.unit_id and stay_dates.date = phn.target_date and snapshot_dates.date = phn.snapshot_date
  left join airdna_market_data as amd on amd.city = du.city and amd.bedrooms = du.bedroom_count and amd.target_date = stay_dates.date and amd.snapshot_date = snapshot_dates.date
  where 1=1
  and du.city != 'North Pole'
  and snapshot_dates.date >= du.bookable_at
)

select *
from query
where 1=1