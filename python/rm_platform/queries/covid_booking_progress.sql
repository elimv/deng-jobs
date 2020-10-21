with final_query as (
with t14_bookings as (
SELECT
  f.city,
  u.bedroom_count as br_count,
  date_trunc('day',booked_at)::date as booked_at,
  case when datediff('day',check_in_dt, check_out_dt) >= 14 then 1 else 0 end as extended_stay,
  f.length_of_stay as booked_nights
FROM {{ prod_repl_db }}.core_data_models.fact_inquiry f
JOIN {{ prod_repl_db }}.core_data_models.dim_unit u ON f.unit_id = u.id
WHERE f.state in ('rented','completed','booked')
  and booked_at between current_date-14 and current_date-1
  and u.corporate_sales_booking != TRUE
),

city_overview as (
SELECT
  city,
  br_count,
  booked_at,
  sum(case when extended_stay = 1 then booked_nights else 0 end) as extended_stay_bookings,
  sum(booked_nights) as total_bookings,
  case when round(extended_stay_bookings/total_bookings,2) < 0.20 then 0.20
       when round(extended_stay_bookings/total_bookings,2) > 0.80 then 0.80
       else round(extended_stay_bookings/total_bookings,2) end as percentage_es,
  round(1-percentage_es,2) as percentage_str
FROM t14_bookings
GROUP BY 1,2,3
HAVING total_bookings > 0 --added
),

bc_weights as (
SELECT
  c.city,
  c.br_count,
  round(avg(percentage_es),3) as percentage_es,
  round(avg(percentage_str),3) as percentage_str
FROM city_overview c
GROUP BY 1,2
),

str_booking_curve as (
SELECT
  city,
  case when property_size = '3+' then '4' else property_size end as property_size, --to avoid '3+' error
  stay_type,
  target_date,
  snapshot_date,
  round(booking_pct,3) as booking_pct,
  target_date - snapshot_date as dba  --added to easily join to es in later subquery
FROM {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay
WHERE stay_type = '<14'
    and target_date = current_date --added to remove duplicates (sanity check)
),

es_booking_curve as (
    with bookings as (
    SELECT
      cdm.date::date as stay_date
      ,du.id as unit_id
      ,du.city
      ,du.building_ref
      ,du.bedroom_count as bedroom_count
      ,fi.inquiry_id
      ,cdm.date::date - fi.booked_at::date as dba
      ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') then 1 else 0 end as room_nights
      ,fi.length_of_stay as los
    FROM {{ prod_repl_db }}.core_data_models.agg_unit_economics_daily as cdm
    LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit as du ON du.id = cdm.unit_id
    LEFT JOIN {{ prod_repl_db }}.core_data_models.fact_inquiry as fi ON cdm.date_status_id = fi.inquiry_id
      and cdm.table_source = fi.table_source
      and cdm.date_status_derived in ('st_booked', 'lt_booked')
    WHERE cdm.date_status_derived is not null
      and cdm.date_status_derived != 'not available'
      --and cdm.days_on_str > 90 --removed
      and du.corporate_sales_booking != TRUE --added to remove LTR units
    ),

    segment_bookings as (
    SELECT *,
      count(distinct unit_id) over(partition by city, building_ref,bedroom_count) as segment_size
    FROM bookings
    ),

es_roomnights as (
SELECT
    city,
    case when to_char(bedroom_count) >= 4 then '4' else to_char(bedroom_count) end as br_adj,
    dba,
    sum(room_nights) as rns,
    sum(rns) over(partition by city, br_adj) as total_rns,
    rns/total_rns as bpc
FROM segment_bookings
WHERE stay_date between current_date-45 and current_date-1
    and dba between 0 and 120 --changed from 90 to 120 given AIRDNA data is now available until 120 DBA
    --and segment_size >= 2
    and los >= 14
GROUP BY 1,2,3
)

SELECT
    city,
    br_adj as property_size,
    dba,
    round(sum(bpc) over (partition by city, br_adj order by city, br_adj, dba desc rows between unbounded preceding and current row),3) as booking_pct
FROM es_roomnights
),

bc_segments as (
SELECT distinct
city,
property_size,
city_id,
target_date,
snapshot_date,
target_date-snapshot_date as dba
FROM {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay
),

bc_segments_adjusted as (
SELECT
    city,
    case when property_size = '3+' then '4' else property_size end as property_size,
    city_id,
    target_date,
    snapshot_date,
    dba
FROM bc_segments
),

bc_values as (
SELECT
    b.*,
    round(s.booking_pct,3) as str_booking_pct,
    e.booking_pct as es_booking_pct,
    case when e.booking_pct is null and lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.dba desc) is null then 0
         when e.booking_pct is null and lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.dba desc) is not null then lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.dba desc)
         else e.booking_pct end as new_es_booking_pct
FROM bc_segments_adjusted b
JOIN str_booking_curve s ON b.city = s.city
    and b.property_size = s.property_size and b.dba = s.dba --instead of joining on both target-date and snapshot-date, I joined by DBA given the internal Sonder ES query
LEFT JOIN es_booking_curve e ON b.city = e.city --changed to left join
    and b.property_size = e.property_size and b.dba = e.dba
)

SELECT
    b.city,
    b.property_size::char as property_size,
    b.target_date - b.snapshot_date as dba,
    b.city_id,
    b.target_date,
    b.snapshot_date,
    case when dba = 80 and new_es_booking_pct = 0 then true else false end as criterion_3, --criterion for sonder segments that have very little interanl sonder data to use airbnb bpcs instead
    count(distinct criterion_3) over (partition by b.city, b.property_size) as criterion_4, --column where 2 = only use airbnb bpcs, 1 = weight both sonder and airbnb based on booked-nights trailing 14 days. this doesn't need to be partitioned by target-date because every target-date has the same bpc
    w.percentage_str,
    w.percentage_es,
    b.str_booking_pct,
    b.new_es_booking_pct,
    round(case when criterion_4 = 2 then 1 when Criterion_4 = 1 then w.percentage_str else 'Error' end,3) as percentage_str_adj,--new: takes true STR weight if Criterion 4 =1, or sets it equal to 100% if Criterion 4 is = 2
    round((1-percentage_str_adj),3) as percentage_es_adj, --new
    round((b.str_booking_pct * w.percentage_str) + (b.new_es_booking_pct * w.percentage_es),3) as booking_pct,--use when Criterion_4 = 1
    round((b.str_booking_pct * percentage_str_adj) + (b.new_es_booking_pct * percentage_es_adj),3) as booking_pct_new, --use when Criterion_4 = 2
    --CASE WHEN DBA = 0 AND booking_pct < 1 THEN 'Exclude' ELSE 'Include' END AS Criterion_1, --added: booking_pct will be less than 1 at 0 DBA if there is no Sonder internal BPC, in which case we should use booking_pct_new
    --COUNT(distinct Criterion_1) OVER(PARTITION BY b.city, b.property_size) AS Criterion_2, --added
    case when percentage_str_adj <> w.percentage_str then 1 else 0 end as ultimate_criterion --this is just a sanity-check
FROM bc_values b
JOIN bc_weights w ON b.city = w.city
    and case when b.property_size in ('3+','4+') then left(b.property_size,1)  else b.property_size end = to_char(w.br_count)
    and property_size in ('0','1','2','3','4') --added to exclude property_size 01 that will be calculated later in query using a Sonder unit-weighted approach

),

One_bedroom_BPCs as (
SELECT
    city,
    property_size,
    DBA,
    city_id,
    target_date,
    snapshot_date,
    round(booking_pct_new,3) as booking_pct_one_bedroom
FROM final_query
WHERE property_size ='1'
),

Studio_BPCs as (
SELECT
    city,
    property_size,
    DBA,
    city_id,
    target_date,
    snapshot_date,
    round(booking_pct_new,3) as booking_pct_studio
FROM final_query
WHERE property_size = '0'
),

Studios_One_Bedrooms_BPC as (
SELECT
    city,
    property_size,
    DBA,
    city_id,
    target_date,
    snapshot_date,
    booking_pct_studio,
    booking_pct_one_bedroom
FROM One_bedroom_BPCs
LEFT JOIN Studio_BPCs USING (city, dba, target_date)
),

Weights_Studios_Ones as (
SELECT
    distinct city,
    bedroom_count as Property_size,
    --current_date()-bookable_at::date AS days_live,
    count(*) over(partition by city, bedroom_count) as segment_size,
    count(*) over(partition by city) as segment_total,
    round(segment_size/segment_total,3) as percentage
FROM {{ prod_repl_db }}.core_data_models.dim_unit
WHERE bedroom_count in (0,1)
    and life_status in ('complete','on_boarding')
    and bookable_at is not null
    and current_date - bookable_at::date > 90
),

Booking_Curve_0_1 as (
SELECT
    So.city,
    case when So.property_size = '1' then '01' else 'Error' end as property_size,
    So.dba,
    So.city_id,
    So.target_date,
    So.snapshot_date,
    case when booking_pct_studio is null then booking_pct_one_bedroom else booking_pct_studio end as booking_pct_studio_new,
    case when booking_pct_one_bedroom is null then 0 else booking_pct_one_bedroom end as booking_pct_one_bedroom_new,
    WW.Percentage as percentage_1brs,
    1 - percentage_1brs as percentage_studios,
    round((booking_pct_studio_new * percentage_studios) + (percentage_1brs * booking_pct_one_bedroom_new),3) as booking_pct_new
FROM Studios_One_Bedrooms_BPC So
JOIN Weights_Studios_Ones WW ON So.city = WW.city and So.property_size = WW.property_size
),

ultimate_subquery as (
SELECT
    Booking_Curve_0_1.city,
    Booking_Curve_0_1.property_size,
    Booking_Curve_0_1.DBA,
    Booking_Curve_0_1.city_id,
    Booking_Curve_0_1.target_date,
    Booking_Curve_0_1.snapshot_date,
    Booking_Curve_0_1.booking_pct_new
FROM Booking_Curve_0_1

UNION ALL

SELECT
    final_query.city,
    final_query.property_size as property_size,
    final_query.dba,
    final_query.city_id,
    final_query.target_date,
    final_query.snapshot_date,
    final_query.booking_pct_new
FROM final_query
WHERE final_query.city not in ('Mexico City')

UNION ALL

SELECT
    final_query.city,
    final_query.property_size as property_size,
    final_query.dba,
    final_query.city_id,
    final_query.target_date,
    final_query.snapshot_date,
    final_query.new_es_booking_pct as booking_pct_new
FROM final_query
WHERE final_query.city in ('Mexico City')
)

SELECT
 city,
 city_id,
 nvl(target_date, to_date('1999-12-31')) as target_date,
 nvl(snapshot_date, to_date('1999-12-31')) as snapshot_date,
 nvl(round(booking_pct_new,3),0) as booking_pct,
 nvl(case when property_size = '4' then '3+' else property_size end,'NULL') as property_size
FROM ultimate_subquery
WHERE 1=1
   and city_id is not null
   and city is not null