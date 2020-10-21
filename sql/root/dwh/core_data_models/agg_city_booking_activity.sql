{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


SELECT
  au.date,
  au.unit_id,
  u.city_id,
  u.city,
  sum(au.str_booked) as str_booked,
  sum(au.str_cancelled) as str_cancelled,
  sum(au.str_cancellation) as str_cancellation,
  sum(au.ltr_booked) as ltr_booked,
  sum(au.ltr_cancelled) as ltr_cancelled,
  sum(au.ltr_cancellation) as ltr_cancellation,
  sum(au.booked_rev) as booked_rev,
  sum(au.cancelled_rev) as cancelled_rev,
  sum(au.cancellation_rev) as cancellation_rev
-- ,sum(au.total_rev) as total_rev
FROM {{ref('agg_unit_booking_activity')}} au
LEFT JOIN {{ref('dim_unit')}} u ON au.unit_id = u.id
WHERE 1=1
    and au.date is not null
    and u.city_id is not null
GROUP BY 1, 2, 3, 4