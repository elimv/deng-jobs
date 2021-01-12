/*identifying the latest OR target for each date*/
WITH occupancy_targets as (
SELECT
     to1.city
    ,to1.city_id
    ,to1.property_size
    ,to1.target_date
    ,to1.report_date
    ,to2.max_report_date
    ,max(to1.occ_rate) as occ_rate
FROM {{rmp_db}}.rm_platform.target_occ_rate_archived to1
LEFT JOIN (SELECT
            city,
            city_id,
            property_size,
            target_date,
            max(report_date) as max_report_date
           FROM {{rmp_db}}.rm_platform.target_occ_rate_archived
           GROUP BY 1,2,3,4) to2
ON to1.city_id = to2.city_id
    and to1.property_size = to2.property_size
    and to1.target_date = to2.target_date
    and to1.report_date = to2.max_report_date
WHERE 1=1
    and to1.report_date <= to1.target_date
    and to1.report_date = to2.max_report_date
GROUP BY 1,2,3,4,5,6
)

/*creating the pre-covid target booking curves*/
, precovid_booking_curve as (
SELECT
     bp.city
    ,bp.city_id
    ,case when bp.property_size = '4+' then '4' else bp.property_size end as property_size
    ,bp.target_date
    ,bp.snapshot_date
    ,datediff(day, bp.snapshot_date, bp.target_date) as dba
    ,bp.booking_pct as target_occ_progress
    ,ot.occ_rate as target_occ
    ,bp.booking_pct * ot.occ_rate as td_bc
FROM {{rmp_db}}.rm_platform.market_booking_progress bp
LEFT JOIN occupancy_targets ot
ON bp.city = ot.city
    and bp.property_size = ot.property_size
    and bp.target_date = ot.target_date
WHERE 1=1
    and bp.property_size in ('0', '1', '2', '3', '4+')
)

/*creating the covid booking curves*/
, covid_booking_curve as (
SELECT
     b.city
    ,b.city_id
    ,case when o.property_size = '4+' then '4' else o.property_size end as property_size
    ,b.target_date
    ,b.snapshot_date
    ,b.target_date - b.snapshot_date as dba
    ,b.load_date
    ,o.report_date
    ,o.occ_rate as covid_occ_rate
    ,b.booking_pct as covid_bpc_snapshot
    ,b2.booking_pct as covid_bpc_today
    ,covid_occ_rate * covid_bpc_snapshot as covid_bc_snapshot
    ,covid_occ_rate * covid_bpc_today as covid_bc_today
FROM {{rmp_db}}.rds_sync.covid_booking_progress b
LEFT JOIN occupancy_targets o ON b.city = o.city
    and b.target_date = o.target_date
    and b.property_size = o.property_size
LEFT JOIN {{rmp_db}}.rds_sync.covid_booking_progress b2 ON b.city = b2.city
    and b.property_size = b2.property_size
    and b.target_date = b2.target_date
    and b.snapshot_date = b2.snapshot_date
    and b2.load_date = (SELECT max(load_date) FROM {{rmp_db}}.rds_sync.covid_booking_progress)
WHERE 1=1
    and b.property_size in ('0', '1', '2', '3', '4+')
    and b.load_date = least(b.snapshot_date,(SELECT max(load_date) FROM {{rmp_db}}.rds_sync.covid_booking_progress))
)

--/*creating airbnb comp dataset*/
--, airdna_market_data as (
--SELECT
--    a.*
--    ,case when a.market = 'washington' then 'Washington D.C.'
--    when a.market = 'sanfrancisco' then 'San Francisco'
--    when a.market = 'sandiego' then 'San Diego'
--    when a.market = 'sanantonio' then 'San Antonio'
--    when a.market = 'newyork' then 'New York City'
--    when a.market = 'neworleans' then 'New Orleans'
--    when a.market = 'mexicocity' then 'Mexico City'
--    else initcap(a.market) end as city
--    ,a.target_date - a.dba as snapshot_date
--    ,b.target_date as target_date_yoy
--    ,b.nights_booked as nights_booked_yoy
--    ,b.nights_available as nights_available_yoy
--    ,b.booked_adr as booked_adr_yoy
--    ,b.unbooked_adr as unbooked_adr_yoy
--FROM dwh.demand_ds.market_metrics_dba_br a
--LEFT JOIN dwh.demand_ds.market_metrics_dba_br b ON a.market = b.market
--    and a.bedrooms = b.bedrooms
--    and a.dba = b.dba
--    and a.target_date - 364 = b.target_date
--)

/*identifying building closures*/
, building_closures as (
SELECT distinct
    cdm.date::date as date
    ,du.building_ref
    ,sum(case when cdm.date_status_derived in ('internal_hold') then 1 else 0 end) over (partition by cdm.date::date, du.building_ref) as count_holds --all holds
    ,sum(case when cdm.date_status_derived is not null then 1 else 0 end) over (partition by cdm.date::date, du.building_ref) as count_inventory --all units in a building
    ,case when count_holds > 2 and count_holds = count_inventory then 1 else 0 end as closure_flag --building is closed if holds count = unit count and unit count > 2
FROM {{prod_repl_db}}.core_data_models.agg_unit_economics_daily cdm
LEFT JOIN {{prod_repl_db}}.core_data_models.dim_unit du ON du.id = cdm.unit_id
WHERE 1=1
    and cdm.date_status_derived != 'not available'
)

SELECT
    /*date info*/
     stay_dates.date::date as stay_date
    ,dayname(stay_date) as stay_date_dow
    ,snapshot_dates.date::date as snapshot_date
    ,stay_date - snapshot_dates.date::date as stay_date_dba
    ,case when snapshot_dates.date::date = least(current_date - 1, max(cdm.snapshot_date) over (partition by stay_dates.unit_id, stay_dates.date::date) ) then 1 else 0 end as current_snapshot
    ,dateadd('month', 1, date_trunc('month', stay_date)) - 1 as last_day_of_stay_month
    ,last_day_of_stay_month - snapshot_dates.date::date as days_before_month_end
    ,dateadd('month', 0, date_trunc('month', current_date - 1)) - 1 as last_day_of_previous_month
    ,dateadd('month', 1, date_trunc('month', current_date - 1)) - 1 as last_day_of_current_month
    ,dateadd('month', 2, date_trunc('month', current_date - 1)) - 1 as last_day_of_next_month

    /*unit info*/
    ,du.id as unit_id
    ,du.internal_ref
    ,du.city
    ,du.building_ref
    ,case when du.hotel_product = true then 'Hotel' else du.bedroom_count::string end as bedroom_count_adj
    ,du.life_status
    ,greatest(0, coalesce(stay_dates.date::date - du.bookable_at::date, 0)) as age
    ,du.corporate_sales_booking

    /*inquiry info*/
    ,fi.inquiry_id
    ,fi.table_source
    ,fi.booking_mode
    ,case when cdm.date_status = 'booked' then fi.booked_at::date else null end as booked
    ,case when cdm.date_status = 'booked' then coalesce(fia.parent_inquiry_booked_at::date, fi.booked_at::date) else null end as booked_parent
    ,case when cdm.date_status = 'booked' then fi.check_in_dt::date else null end as arrival
    ,case when cdm.date_status = 'booked' then fi.check_out_dt::date else null end as departure
    ,case when cdm.date_status = 'booked' then greatest(0, arrival - booked) else null end as dba
    ,case when cdm.date_status = 'booked' then greatest(0, stay_date - booked) else null end as dbs
    ,case when cdm.date_status = 'booked' then greatest(0, arrival - booked_parent) else null end as dba_parent
    ,case when cdm.date_status = 'booked' then greatest(0, stay_date - booked_parent) else null end as dbs_parent --this is what is called "Booked DBA" in the dashboard
    ,case when cdm.date_status = 'booked' then greatest(0, departure - arrival) else null end as los
    ,fi.rental_site_name

    /*availability & occupancy info*/
    ,cdm.date_status_id
    ,cdm.date_status_derived
    ,count(distinct stay_dates.unit_id) over (partition by du.building_ref, stay_dates.date::date) as unit_count
    ,case when (cdm.date_status_derived in ('st_booked', 'st_available', 'lt_booked', 'lt_available', 'Employee', 'Partner') or (cdm.date_status_derived = 'internal_hold' and stay_date between du.bookable_at::date and du.approx_dead_date)) and (ih.ih_category is null or ih.ih_category != 'Onboarding/Offboarding/Refresh') and bc.closure_flag = 0 then 1 else 0 end as bookable_hard
    ,case when cdm.date_status_derived in ('st_booked', 'st_available', 'lt_booked', 'lt_available') then 1 else 0 end as bookable_soft
    ,case when cdm.date_status_derived = 'internal_hold' and stay_date between du.bookable_at::date and du.approx_dead_date and (ih.ih_category is null or ih.ih_category != 'Onboarding/Offboarding/Refresh') and bc.closure_flag = 0 then 1 else 0 end as internal_holds
    ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') then 1 else 0 end as room_nights
    ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') and stay_dates.date::date = departure - 1 then 1 else 0 end as departures
    ,case when bc.closure_flag = 1 then 1 else 0 end as closures
    ,case when ih.ih_category = 'Onboarding/Offboarding/Refresh' then 1 else 0 end as on_offboardings
    ,dues.date_status_id as date_status_id_dues
    ,dues.date_status_adj as date_status_adj_dues
    ,case when (dues.date_status_adj in ('st_booked', 'st_available', 'lt_booked', 'lt_available', 'Employee', 'Partner') or (dues.date_status_adj = 'internal_hold' and stay_date between du.bookable_at::date and du.approx_dead_date)) and (ih.ih_category is null or ih.ih_category != 'Onboarding/Offboarding/Refresh') and bc.closure_flag = 0 then 1 else 0 end as bookable_hard_dues
    ,case when dues.date_status_adj in ('st_booked', 'st_available', 'lt_booked', 'lt_available') then 1 else 0 end as bookable_soft_dues
    ,case when dues.date_status_adj = 'internal_hold' and stay_date between du.bookable_at::date and du.approx_dead_date and (ih.ih_category is null or ih.ih_category != 'Onboarding/Offboarding/Refresh') and bc.closure_flag = 0 then 1 else 0 end as internal_holds_dues
    ,case when dues.date_status_adj in ('st_booked', 'lt_booked') then 1 else 0 end as room_nights_dues
    ,case when dues.date_status_adj in ('st_booked', 'lt_booked') and stay_dates.date::date = departure - 1 then 1 else 0 end as departures_dues
    ,case when cdm.date_status_derived is not null then cdm.date_status_id else dues.date_status_id end as date_status_id_adj
    ,case when cdm.date_status_derived is not null then cdm.date_status_derived else dues.date_status_adj end as date_status_derived_adj
    ,case when cdm.date_status_derived is not null then bookable_soft else bookable_soft_dues end as bookable_soft_adj
    ,case when cdm.date_status_derived is not null then bookable_hard else bookable_hard_dues end as bookable_hard_adj
    ,case when cdm.date_status_derived is not null then internal_holds else internal_holds_dues end as internal_holds_adj
    ,case when cdm.date_status_derived is not null then room_nights else room_nights_dues end as room_nights_adj
    ,case when cdm.date_status_derived is not null then departures else departures_dues end as departures_adj

    /*revenue info*/
    ,coalesce(cdm.ltr_base, 0) + coalesce(cdm.ltr_channel_commission, 0) + coalesce(cdm.ltr_cleaning, 0) + coalesce(cdm.ltr_discounts, 0) + coalesce(cdm.str_base, 0) + coalesce(cdm.str_channel_commission, 0) + coalesce(cdm.str_cleaning, 0) + coalesce(cdm.str_discounts, 0) as gross_revenue
    ,coalesce(cdm.ltr_base, 0) + coalesce(cdm.ltr_channel_commission, 0) + coalesce(cdm.ltr_cleaning, 0) + coalesce(cdm.str_base, 0) + coalesce(cdm.str_channel_commission, 0) + coalesce(cdm.str_cleaning, 0) as room_revenue
    ,coalesce(cdm.ltr_base, 0) + coalesce(cdm.ltr_channel_commission, 0) + coalesce(cdm.str_base, 0) + coalesce(cdm.str_channel_commission, 0) as net_revenue
    ,coalesce(cdm.ltr_base, 0) + coalesce(cdm.str_base, 0) as net_net_revenue
    --,case when current_snapshot = 1 and stay_dates.date::date <= current_date - 1 then coalesce(cdm_current.ltr_base, 0) + coalesce(cdm_current.ltr_channel_commission, 0) + coalesce(cdm_current.ltr_cleaning, 0) + coalesce(cdm_current.ltr_discounts, 0) + coalesce(cdm_current.str_base, 0) + coalesce(cdm_current.str_channel_commission, 0) + coalesce(cdm_current.str_cleaning, 0) + coalesce(cdm.str_discounts, 0) else gross_revenue end as gross_revenue_adj
    --,case when current_snapshot = 1 and stay_dates.date::date <= current_date - 1 then coalesce(cdm_current.ltr_base, 0) + coalesce(cdm_current.ltr_channel_commission, 0) + coalesce(cdm_current.ltr_cleaning, 0) + coalesce(cdm_current.str_base, 0) + coalesce(cdm_current.str_channel_commission, 0) + coalesce(cdm_current.str_cleaning, 0) else room_revenue end as room_revenue_adj
    --,case when current_snapshot = 1 and stay_dates.date::date <= current_date - 1 then coalesce(cdm_current.ltr_base, 0) + coalesce(cdm_current.ltr_channel_commission, 0) + coalesce(cdm_current.str_base, 0) + coalesce(cdm_current.str_channel_commission, 0) else net_revenue end as net_revenue_adj
    --,case when current_snapshot = 1 and stay_dates.date::date <= current_date - 1 then coalesce(cdm_current.ltr_base, 0) + coalesce(cdm_current.str_base, 0) else net_net_revenue end as net_net_revenue_adj

    /*price info*/
    ,case when date_status_derived_adj in ('st_available', 'lt_available') then coalesce(phn.price, ph.price) else null end as unbooked_ben_price
    ,case when date_status_derived_adj in ('st_booked', 'lt_booked') then coalesce(phn.price, ph.price) else null end as booked_ben_price

    --/*Airbnb market info*/
    --,amd.nights_booked as airbnb_room_nights_currentyear
    --,amd.nights_available as airbnb_rooms_available_currentyear
    --,amd.booked_adr as airbnb_adr_currentyear
    --,amd.unbooked_adr as airbnb_unbooked_price_currentyear
    --,amd.nights_booked_yoy as airbnb_room_nights_yoy
    --,amd.nights_available_yoy as airbnb_rooms_available_yoy
    --,amd.booked_adr_yoy as airbnb_adr_yoy
    --,amd.unbooked_adr_yoy as airbnb_unbooked_price_yoy

    /*booking curve info*/
    ,pbc.target_occ
    ,pbc.target_occ_progress
    ,pbc.td_bc
    ,cbc.covid_occ_rate
    ,cbc.covid_bpc_snapshot
    ,cbc.covid_bpc_today
    ,cbc.covid_bc_snapshot
    ,cbc.covid_bc_today

    ,current_timestamp::timestamp_ntz as dw_update_at

FROM (SELECT
        unit_id
        ,date
      FROM {{prod_repl_db}}.core_data_models.agg_unit_economics_daily
      WHERE 1=1
        and date between dateadd('month', -13, date_trunc('month', current_date - 1)) and current_date - 1 + 98
        and coalesce(date_status,'not available') != 'not available'
      ) stay_dates
LEFT JOIN {{prod_repl_db}}.flatbook.dates snapshot_dates
    ON stay_dates.date between snapshot_dates.date - (current_date - 1 - stay_dates.date) and snapshot_dates.date + 98

/*daily unit economics*/
LEFT JOIN {{prod_repl_db}}.cdm_snapshots.agg_unit_economics_daily_snapshots cdm
    ON cdm.date::date = stay_dates.date::date
        and cdm.unit_id = stay_dates.unit_id
        and cdm.snapshot_date = snapshot_dates.date::date
        and cdm.date_status_derived != 'not available'
        and cdm.date between dateadd('month', -13, date_trunc('month', current_date - 1)) and current_date - 1 + 98
--LEFT JOIN {{prod_repl_db}}.core_data_models.agg_unit_economics_daily cdm_current
    --ON cdm_current.date::date = stay_dates.date::date
        --and cdm_current.unit_id = stay_dates.unit_id
        --and stay_dates.date::date = snapshot_dates.date::date
        --and stay_dates.date::date < current_date - 1
        --and cdm_current.date_status_derived != 'not available'
LEFT JOIN {{prod_repl_db}}.dashboards.daily_unit_economics_snapshots dues
    ON dues.date::date = stay_dates.date::date
        and dues.unit_id = stay_dates.unit_id
        and dues.snapshot_date = snapshot_dates.date::date
        and dues.date_status_adj is not null

/*units*/
LEFT JOIN {{prod_repl_db}}.core_data_models.dim_unit du
    ON du.id = stay_dates.unit_id

/*inquiries*/
LEFT JOIN {{prod_repl_db}}.core_data_models.fact_inquiry fi
    ON coalesce(cdm.date_status_id, dues.date_status_id) = fi.inquiry_id
        and cdm.table_source = fi.table_source
        and coalesce(cdm.date_status_derived, dues.date_status_adj) in ('st_booked', 'lt_booked')
LEFT JOIN {{prod_repl_db}}.core_data_models.fact_inquiry_adjustment fia
    ON fi.inquiry_id = fia.inquiry_id
        and cdm.table_source = fia.table_source

/*availability*/
LEFT JOIN {{prod_repl_db}}.dashboards.internal_holds ih
    ON ih.id = coalesce(cdm.date_status_id, dues.date_status_id)
        and coalesce(cdm.date_status_derived, dues.date_status_adj) = 'internal_hold'
LEFT JOIN building_closures bc
    ON bc.building_ref = du.building_ref
        and bc.date = stay_dates.date::date

/*prices*/
LEFT JOIN (SELECT distinct * FROM {{prod_repl_db}}.dashboards.price_histories_new) phn
    ON phn.unit_id = stay_dates.unit_id
        and phn.target_date = stay_dates.date::date
        and phn.snapshot_date = snapshot_dates.date::date
LEFT JOIN (SELECT distinct * FROM {{prod_repl_db}}.dashboards.price_histories) ph
    ON stay_dates.unit_id = ph.unit_id
        and stay_dates.date::date = ph.price_dt
        and snapshot_dates.date::date = ph.recorded_at

--/*airbnb comps*/
--LEFT JOIN airdna_market_data amd
--  ON du.city = amd.city
--      and case when du.hotel_product = true then 1 else least(3, du.bedroom_count) end = amd.bedrooms
--      and stay_dates.date::date = amd.target_date
--      and snapshot_dates.date::date = amd.snapshot_date

/*booking curves*/
LEFT JOIN precovid_booking_curve pbc
    ON pbc.city = du.city
        and pbc.property_size = du.bedroom_count
        and pbc.target_date = stay_dates.date::date
        and pbc.snapshot_date = snapshot_dates.date::date

LEFT JOIN covid_booking_curve cbc
    ON cbc.city = du.city
        and cbc.property_size = du.bedroom_count
        and cbc.target_date = stay_dates.date::date
        and cbc.snapshot_date = snapshot_dates.date::date
WHERE 1=1
--  and (stay_date - snapshot_dates.date::date >= 0 or snapshot_dates.date::date = current_date - 1)
    and (cdm.date_status_derived is null or cdm.date_status_derived != 'not available')