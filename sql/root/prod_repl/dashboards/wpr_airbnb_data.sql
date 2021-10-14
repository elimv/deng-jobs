{{
    config(
        materialized="table",
        tags=["revenue_dashboard"]
    )
}}

WITH max_snapdate as (
SELECT
    max(snapshot_date) as snapshot_date,
    target_date,
    ci.name as city
FROM {{source('rmp_rds_sync', 'competitive_calendars')}} cc
JOIN {{source('flatbook', 'cities')}} ci ON cc.city_id = ci.id
GROUP BY 2,3),

competitive_calendars as (
SELECT
    unit_id,
    city_id,
    comp_weight,
    sonder_ucid,
    target_date,
    snapshot_date,
    is_occupied,
    is_available,
    price*rolling_average_rate as price,
    load_date
FROM {{source('rmp_rds_sync', 'competitive_calendars')}}  scc
LEFT JOIN {{source('core_data_models', 'dim_city')}}  dc ON scc.city_id=dc.id
LEFT JOIN {{source('core_data_models', 'dim_currency')}} dcu ON dc.currency_code=dcu.currency_code and scc.target_date=dcu.date
WHERE target_date <= current_date

UNION ALL

SELECT
    unit_id,
    city_id,
    comp_weight,
    sonder_ucid,
    target_date,
    snapshot_date,
    is_occupied,
    is_available,
    price*rolling_average_rate as price,
    load_date
FROM {{source('rmp_rds_sync', 'competitive_calendars')}} scc
LEFT JOIN {{source('core_data_models', 'dim_city')}} dc ON scc.city_id=dc.id
LEFT JOIN {{source('core_data_models', 'dim_currency_planning')}} dcp ON dc.currency_code=dcp.currency_code and scc.target_date=dcp.date
WHERE target_date > current_date
)

SELECT
    target_date,
    city,
    booked_date_maxed as booked_date,
    booked_date_flag_maxed as booked_date_flag,
    sum(case when ((max_is_occupied = 1) and (max_is_available = 1)) then price else 0 end) as Airbnb_sum_booked_price,
    sum(case when ((max_is_occupied = 1) and (max_is_available = 1)) then 1 else 0 end) as Airbnb_count_booked_units,
    sum(case when ((max_is_occupied = 0) and (max_is_available = 1)) then price else 0 end) as Airbnb_sum_unbooked_price,
    sum(case when ((max_is_occupied = 0) and (max_is_available = 1)) then 1 else 0 end) as Airbnb_count_unbooked_units,
    sum(max_is_available) as sum_is_available
FROM
(
 SELECT *,
    max(booked_date) over (partition by target_date, city,sonder_ucid) as booked_date_maxed,
    max(booked_date_flag) over (partition by target_date, city,sonder_ucid) as booked_date_flag_maxed
FROM (
    SELECT
     cc.snapshot_date,
     cc.target_date,
     ci.name as city,
     cc.sonder_ucid,
     price,
     max(is_occupied) as max_is_occupied,
     lag(max_is_occupied,1) over (partition by cc.target_date, city, cc.sonder_ucid order by cc.snapshot_date) pre_is_occupied,
     case when max_is_occupied = 1 and pre_is_occupied = 0 then snapshot_date else null end booked_date,
     case when max_is_occupied = 1 and pre_is_occupied = 0 then 1 else null end booked_date_flag,
     max(is_available) max_is_available
    FROM competitive_calendars cc
    JOIN {{source('flatbook', 'cities')}} ci ON cc.city_id = ci.id
    WHERE cc.is_available != 0
    GROUP BY 1,2,3,4,5
      )
 GROUP BY 1,2,3,4,5,6,7,8,9,10
)
INNER JOIN max_snapdate USING (snapshot_date, target_date, city)
WHERE target_date >= (current_date - interval '26 week')
GROUP BY 1,2,3,4
