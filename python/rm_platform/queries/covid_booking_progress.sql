WITH t14_str_bookings as(
    SELECT
        i.city,
        ud.bedroom_count as br_count,
        date_trunc('day',booked_at)::date as booked_at,
        (case when datediff('day',check_in_dt, check_out_dt) >= 14 then 1 else 0 end) as extended_stay
    FROM {{ prod_repl_db }}.core_data_models.fact_inquiry i
    LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit ud ON i.unit_id = ud.id
    WHERE state = 'booked'
        and booked_at >= current_date() - 14
        and booked_at < current_date()
        and ud.corporate_sales_booking != TRUE
),

t14_lease_bookings as(
  SELECT
    li.city,
    u.br_count,
    li.created_at::date as booked_at,
    (case when li.city is not null then 1 else 0 end) as extended_stay
  FROM {{ prod_repl_db }}.flatbook.lease_inquiries li
  LEFT JOIN {{ prod_repl_db }}.dashboards.units_derived u ON u.id = li.unit_id
  WHERE booked_at between current_date()-14 and current_date()-1
    and state in ('rented','completed')
),

t14_bookings as (
  SELECT *
  FROM t14_str_bookings
  UNION ALL
  SELECT *
  FROM t14_lease_bookings
),

city_overview as (
  SELECT
    city,
    br_count,
    booked_at,
    sum(extended_stay) as extended_stay_bookings,
    count(*) as total_bookings,
    (case when round(extended_stay_bookings/total_bookings,2) < 0.20 then 0.20 
          when round(extended_stay_bookings/total_bookings,2) > 0.80 then 0.80
        else round(extended_stay_bookings/total_bookings,2) end) as percentage_es,
    round(1-percentage_es,2) as percentage_str
  FROM t14_bookings
  GROUP BY 1,2,3
),

bc_weights as (
  SELECT
    c.city,
    c.br_count,
    round(avg(percentage_es),2) as percentage_es,
    round(avg(percentage_str),2) as percentage_str
  FROM city_overview c
  GROUP BY 1,2
),

str_booking_curve as (
  SELECT * FROM {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay
  WHERE stay_type = '<14'
),

es_booking_curve as (
  SELECT * FROM {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay
  WHERE stay_type = '14-29'
),

bc_segments as (
   SELECT distinct
       city,
       property_size,
       city_id,
       target_date,
       snapshot_date
   FROM {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay
),

bc_values as (
  SELECT
    b.*,
    s.booking_pct as str_booking_pct,covid_booking_progress_by_stay
    e.booking_pct as es_booking_pct
  FROM bc_segments b
  JOIN str_booking_curve s ON b.city = s.city and b.property_size = s.property_size
                          and b.target_date = s.target_date and b.snapshot_date = s.snapshot_date
  JOIN es_booking_curve e ON b.city = e.city and b.property_size = e.property_size
                         and b.target_date = e.target_date and b.snapshot_date = e.snapshot_date
)

SELECT
    b.city,
    b.city_id,
    nvl(b.target_date, to_date('1999-12-31')) as target_date,
    nvl(b.snapshot_date, to_date('1999-12-31')) as snapshot_date,
    nvl(((b.str_booking_pct*w.percentage_str) + (b.es_booking_pct*w.percentage_es)),0) as booking_pct,
    nvl(b.property_size,'NULL') as property_size
FROM bc_values b
JOIN bc_weights w ON b.city = w.city
                 and (case when b.property_size in ('3+','4+') then left(b.property_size,1)
                           when b.property_size = '01' then '1' end) = to_char(w.br_count)
WHERE 1=1
    and b.city_id is not null
    and b.city is not null
