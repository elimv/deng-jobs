{{
    config(
        materialized="table",
        tags=["revenue_dashboard"]
    )
}}

--selects the minimum bookable date at a city level to flag if a city is new or existing - this filter was requested by RMs
WITH min_bookable_date_city AS (
  SELECT
    city
    ,MIN(date) AS city_live_date
  FROM {{source('core_data_models', 'dim_unit')}} du
  INNER JOIN {{source('core_data_models', 'agg_unit_economics_daily')}} ed
      ON du.id = ed.unit_id AND du.bookable_at::date = ed.date
  WHERE UPPER(date_status) IN ('BOOKED', 'AVAILABLE')
      AND date >='2018-01-01' --several cities have launched once and then subsequently closed in the last few years
  GROUP BY 1),

-- selects the minimum bookable date at a unit level, ensuring that date is bookable and does not have an internal hold status
-- required as a dimension for dashboard
min_bookable_date_unit AS (
  SELECT
    unit_id
    ,MIN(date) AS live_date_modified
  FROM {{source('core_data_models', 'agg_unit_economics_daily')}} ed
  WHERE UPPER(date_status) IN ('BOOKED', 'AVAILABLE')
  GROUP BY 1),

-- shows which units have min bookable dates on days that are on internal hold
-- therefore allowing us to later work out the true live date of a unit
unavailable_live_date AS (
  SELECT
    unit_id,
    date,
    bookable_at::date AS bookable_at,
    date_status
  FROM {{source('core_data_models', 'dim_unit')}} du
  INNER JOIN {{source('core_data_models', 'agg_unit_economics_daily')}} ed
    ON du.id = ed.unit_id AND du.bookable_at::date = ed.date --joining bookable at to date limits the ED dates being shown to the bookable at date only so there will only be one record for each unit
  WHERE UPPER(date_status) NOT IN ('BOOKED', 'AVAILABLE')),

-- gives all unit data and modified live date
unit_data AS (
  SELECT
    id AS unit_id
    ,building_ref
    ,building_id
    ,street_address
    ,postal_code
    ,longitude
    ,latitude
    ,city_id
    ,du.city
    ,region
    ,world_region
    ,bedroom_count
    ,hotel_product AS Hotel_flag
    ,CASE WHEN to_char(bedroom_count) >= '4' THEN '4+' ELSE to_char(bedroom_count) END bed_count_segments
    ,bookable_at --a unit can be on internal hold on this date hence the modified live date
    ,availability_start_date
    ,CASE WHEN unit_id IN (SELECT unit_id FROM unavailable_live_date) THEN live_date_modified ELSE bookable_at END live_date
    ,approx_dead_date
  FROM {{source('core_data_models', 'dim_unit')}} du
  LEFT JOIN {{source('rmp_db', 'wpr_dashboard_regions')}} r ON du.city = r.city
  INNER JOIN min_bookable_date_unit mbu ON du.id = mbu.unit_id
  WHERE r.city != 'City'),

--gathering all the booking data at a unit and stay date level - also includes monthly lags required for mom functions - gone with average of 30 days for each mom lag
booking_data AS (
  SELECT
    target_date
    ,target_month
    ,unit_id
    ,city_id
    ,city
    ,New_city_flag
    ,building_ref
    ,building_id
    ,street_address
    ,postal_code
    ,region
    ,world_region
    ,bedroom_count
    ,bed_count_segments
    ,live_date
    ,days_live
    ,SUM(checkouts) AS total_checkouts
    ,SUM(dba) AS total_dba
    ,dba_buckets
    ,SUM(los) AS total_los
    ,los_bucket
    ,es_str_bucket
    ,channel
    ,SUM(room_rev) AS total_revenue
    ,LAG(total_revenue,30) over (partition BY unit_id ORDER BY target_date ASC) AS total_rev_lm
    ,LAG(total_revenue,60) over (partition BY unit_id ORDER BY target_date ASC) AS total_rev_lm2
    ,LAG(total_revenue,90) over (partition BY unit_id ORDER BY target_date ASC) AS total_rev_lm3
    ,SUM(booked_nights) AS total_booked_nights
    ,LAG(total_booked_nights,30) over (partition BY unit_id ORDER BY target_date ASC) AS total_booked_nights_lm
    ,LAG(total_booked_nights,60) over (partition BY unit_id ORDER BY target_date ASC) AS total_booked_nights_lm2
    ,LAG(total_booked_nights,90) over (partition BY unit_id ORDER BY target_date ASC) AS total_booked_nights_lm3
    ,SUM(bookable_nights) AS total_available_nights
    ,LAG(total_available_nights,30) over (partition BY unit_id ORDER BY target_date ASC) AS total_availble_nights_lm
    ,LAG(total_available_nights,60) over (partition BY unit_id ORDER BY target_date ASC) AS total_availble_nights_lm2
    ,LAG(total_available_nights,90) over (partition BY unit_id ORDER BY target_date ASC) AS total_availble_nights_lm3
    ,SUM(total_revenue) over (partition BY target_date,city) AS total_city_revenue
    ,SUM(total_booked_nights) over (partition BY target_date,city) AS total_city_booked_nights
    ,SUM(total_available_nights) over (partition BY target_date,city) AS total_city_bookable_nights
    ,hotel_flag
  FROM (
    SELECT
      ca.date AS target_date
      ,month_start_date AS target_month
      ,days_in_month
      ,ed.unit_id
      ,ud.city_id
      ,ud.city
      ,CASE WHEN datediff('week',city_live_date, target_date) <=26 THEN 1 ELSE 0 END new_city_flag --6 month flag
      ,ud.building_ref
      ,ud.building_id
      ,ud.street_address
      ,ud.postal_code
      ,ud.region
      ,ud.world_region
      ,ud.bedroom_count
      ,ud.bed_count_segments
      ,ud.live_date
      ,datediff('day',ud.live_date,target_date) days_live
      ,inquiry_dt
      ,CASE WHEN (check_out_dt - interval '1 day') = target_date THEN 1 ELSE 0 END checkouts
      ,booked_at
      ,check_in_dt
      ,check_out_dt
      ,datediff('day',fi.booked_at,fi.check_in_dt) AS dba
      ,CASE WHEN datediff('day',fi.booked_at,fi.check_in_dt)<=7 THEN '0-7'
            WHEN datediff('day',fi.booked_at,fi.check_in_dt)>7 AND datediff('day',fi.booked_at,fi.check_in_dt)<=30 THEN '8-30'
            WHEN datediff('day',fi.booked_at,fi.check_in_dt)>30 THEN '30+' END AS dba_buckets
      ,datediff('day',fi.check_in_dt,fi.check_out_dt) los
      ,CASE WHEN datediff('day',fi.check_in_dt,fi.check_out_dt)<=7 THEN '0-7'
            WHEN datediff('day',fi.check_in_dt,fi.check_out_dt)>7 AND datediff('day',fi.check_in_dt,fi.check_out_dt)<=30 THEN '8-30'
            WHEN datediff('day',fi.check_in_dt,fi.check_out_dt)>30 THEN '30+' END AS LOS_bucket
      ,CASE WHEN datediff('day',fi.check_in_dt,fi.check_out_dt)<14 THEN 'STR'
            WHEN datediff('day',fi.check_in_dt,fi.check_out_dt)>=14 THEN 'ES' END AS ES_STR_bucket
      ,rental_site_name AS channel
      ,ed.room_rev
      ,CASE WHEN UPPER(ed.date_status) ='BOOKED' THEN 1 ELSE 0 END AS booked_nights
      ,CASE WHEN UPPER(ed.date_status) in ('AVAILABLE','BOOKED') THEN 1 ELSE 0 END AS bookable_nights
      ,hotel_flag
    FROM {{source('core_data_models', 'dim_date')}} ca
    LEFT JOIN {{source('core_data_models', 'agg_unit_economics_daily')}} ed ON ca.date = ed.date
    LEFT JOIN {{source('core_data_models', 'fact_inquiry')}} fi
        ON ed.date_status_id = fi.inquiry_id AND ed.table_source = fi.table_source

    INNER JOIN unit_data ud ON ed.unit_id = ud.unit_id
    INNER JOIN min_bookable_date_city MC ON ud.city = mc.city
    WHERE UPPER(date_status) IN ('BOOKED','AVAILABLE')
        AND ud.approx_dead_date >= ca.date
    )
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,19,21,22,23,39)

--final output joined to building refs in ramp so data pull is reduced
SELECT
*
FROM (
  SELECT
    target_date
    ,target_month
    ,bd.unit_id
    ,city_id
    ,city
    ,new_city_flag
    ,bd.building_ref
    ,building_id
    ,hotel_flag
    ,street_address
    ,postal_code
    ,region
    ,world_region
    ,bd.bedroom_count AS bedroom_count_old
    ,bed_count_segments AS bed_count_segments_old
    ,CASE WHEN to_char(hf.hotel_flag) = '1' THEN 'Hotel' ELSE to_char(bd.bedroom_count) END AS bedroom_count
    ,CASE WHEN to_char(hf.hotel_flag) = '1' THEN 'Hotel' ELSE to_char(bed_count_segments) END AS bed_count_segments
    ,live_date
    ,days_live
    ,bd.total_checkouts
    ,bd.total_dba
    ,bd.dba_buckets
    ,bd.total_los
    ,bd.los_bucket
    ,bd.es_str_bucket
    ,bd.channel
    ,bd.total_revenue
    ,bd.total_rev_lm
    ,total_rev_lm2
    ,total_rev_lm3
    ,bd.total_booked_nights
    ,bd.total_booked_nights_lm
    ,total_booked_nights_lm2
    ,total_booked_nights_lm3
    ,bd.total_available_nights
    ,bd.total_availble_nights_lm
    ,total_availble_nights_lm2
    ,total_availble_nights_lm3
    ,bd.total_city_revenue
    ,bd.total_city_booked_nights
    ,bd.total_city_bookable_nights
    ,COUNT(bd.unit_id) over (partition BY bd.building_ref, target_date) total_original_sonder_units
  FROM booking_data bd
  LEFT JOIN
    (SELECT
        building_ref
        ,bedroom_count
        ,MAX(CASE WHEN hotel_product = 'TRUE' THEN 1 ELSE 0 END) hotel_flag
    FROM {{source('core_data_models', 'dim_unit')}} du
    GROUP BY 1,2) hf USING (building_ref,bedroom_count)
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41--,42,43,44
  ) bd
  INNER JOIN
  (SELECT
    uw.building_ref
    ,uw.bedroom_count
  FROM {{source('dashboards', 'gcm_ramp_uw_data')}} uw
  GROUP BY 1,2) uw USING (building_ref, bedroom_count)
