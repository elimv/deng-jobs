{{config(materialized="table")}}

WITH max_snapdate as (
SELECT
    max(snapshot_date) as snapshot_date,
    target_date,
    ci.name as city
FROM {{source('rmp_rds_sync', 'competitive_calendars')}} cc
JOIN {{source('flatbook', 'cities')}} ci ON cc.city_id = ci.id
WHERE cc.load_date = (SELECT max(load_date) FROM {{source('rmp_rds_sync', 'competitive_calendars')}})
GROUP BY 2,3)

SELECT
    target_date,
    city,
    booked_date,
    booked_date_flag,
    sum(case when ((max_is_occupied = 1) and (max_is_available = 1)) then price else 0 end) as Airbnb_sum_booked_price,
    sum(case when ((max_is_occupied = 1) and (max_is_available = 1)) then 1 else 0 end) as Airbnb_count_booked_units,
    sum(case when ((max_is_occupied = 0) and (max_is_available = 1)) then price else 0 end) as Airbnb_sum_unbooked_price,
    sum(case when ((max_is_occupied = 0) and (max_is_available = 1)) then 1 else 0 end) as Airbnb_count_unbooked_units,
    sum(max_is_available) as sum_is_available
FROM
    (SELECT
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
    FROM {{source('rmp_rds_sync', 'competitive_calendars')}} cc
    JOIN {{source('flatbook', 'cities')}} ci on cc.city_id = ci.id
    WHERE cc.load_date = (SELECT max(load_date) FROM {{source('rmp_rds_sync', 'competitive_calendars')}})
        and cc.is_available != 0
        and cc.target_date >= (current_date - interval '26 week')
    GROUP BY 1,2,3,4,5)
JOIN max_snapdate
USING (snapshot_date,target_date,city)
GROUP BY 1, 2, 3, 4
