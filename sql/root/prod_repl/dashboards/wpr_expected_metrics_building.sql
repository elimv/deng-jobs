{{
    config(
        materialized="table",
        tags=["revenue_dashboard"]
    )
}}


-- AIM -- this code is used to show what was expected to happen for a snapshot date and target date combo vs
-- what actually happened on that snapshot date for a specific target date
-- Note -- dates based on the min/maz snapshot and target dates available in all tables within the query
-- city level as table does not go to building or unit level
-- looks at expected (forward looking) metrics infront of the snapshot date
-- cbp section of query is used to obtain the booking pct for the current snapshot date and future snapshot dates for a specific target date, city and property size
-- rds sync has been used so we can look at a wider range of dates -- same principle applies for all rds tables throughout the query
WITH covid_booking_progress as (
SELECT
    city,
    city_id,
    target_date,
    snapshot_date,
    booking_pct,
    property_size,
    lag(booking_pct,7) over (partition by city, property_size, target_date order by snapshot_date asc) as t7_booking_pct,
    lag(booking_pct,14) over (partition by city, property_size, target_date order by snapshot_date asc) as t14_booking_pct,
    lag(booking_pct,28) over (partition by city, property_size, target_date order by snapshot_date asc) as t28_booking_pct
FROM (SELECT
      --selected 7,14 and 28 as f buckets based on snap shot date as these seem to be the most popular views in Sonder
        bp.city,
        bp.city_id,
        bp.target_date,
        bp.snapshot_date,
        bp.booking_pct,
        bp.property_size,
        case when target_date<=current_date then (lead(load_date) over (partition by city, city_id, target_date,snapshot_date,property_size order by load_date)) when target_date>current_date then (max(load_date) over (partition by city, city_id, target_date,snapshot_date,property_size)) else null end following_load_date
        ,load_date -- not included in rm platform table but included in rds sync and causes duplication of other fields as it equals the target date and the day after the target date
      FROM {{source('rmp_rds_sync', 'covid_booking_progress')}} bp)
WHERE 1=1
    and (case when target_date<=current_date then following_load_date = target_date --joined on following load date as this is gives same booking pct for each target date as in rm database table
              when target_date>current_date then following_load_date = load_date else null end)
    and (current_date > snapshot_date and snapshot_date > (current_date - interval '140 day'))
    and ((current_date + interval '126 day') > target_date and target_date > (current_date - interval '139 day'))
    and property_size in ('0','1','2','3','4+')
),

booking_curve as ( --city level as table does not go down to building or unit id
--looks at expected (forward looking) metrics infront of the snapshot date
--bc section of query establishes what the occupancy and pick up will be for todays snapshot date (for a specific target date, city and property size) and also what the occupancy and pick up will be in the next 7,4,28 days.
--it does this by using the booking pct for today, in +7, +14 and +28 days time and then multiplies that based on the target occ rate which is also based on specific snapshot date/report date and target date. (The report date in the target occ rate table gives a range of dates which the snapshot date may fall between hence the between clause in the join.)
SELECT
    bp.snapshot_date,
    bp.city,
    bp.city_id,
    bp.property_size,
    bp.target_date,
    t.occ_rate as final_occupancy, --expected final occupancy for a target date based on a specific snapshot date
    bp.booking_pct * final_occupancy as occupancy_t_0, --expected occupancy on the snapshot date for a specific target date
    bp.t7_booking_pct * final_occupancy as occupancy_t_7, --expected occupancy in 7 days after the snapshot date for a specific target date
    bp.t14_booking_pct * final_occupancy as occupancy_t_14,
    bp.t28_booking_pct * final_occupancy as occupancy_t_28,
    occupancy_t_7 - occupancy_t_0 as pickup_t7, --expected pickup (gain in occupancy) between the snapshot date and 7 days after the snapshot date for a specific target date
    occupancy_t_14 - occupancy_t_0 as pickup_t14,
    occupancy_t_28 - occupancy_t_0 as pickup_t28,
    final_occupancy - occupancy_t_0 as total_pickup --expected total pick up for a target date based on a specific snapshot date
FROM covid_booking_progress bp
JOIN (SELECT *,
        date(lead(report_date) over (partition by city_id,property_size,target_date order by report_date)) - interval '1 day' end_report_date,
        case when end_report_date is null then current_date else end_report_date end final_report_date
      FROM {{source('rmp_db', 'target_occ_rate_archived')}} t --gives target occ rate for a wider range of snapshot dates
     ) t ON bp.city_id = t.city_id and bp.property_size = t.property_size
          and bp.target_date = t.target_date
          and bp.snapshot_date between t.report_date and t.final_report_date
WHERE 1=1
    and to_char(bp.property_size) in ('0','1','2','3','4+')
    and (current_date > bp.snapshot_date and bp.snapshot_date > (current_date - interval '140 day'))
    and ((current_date + interval '126 day') > bp.target_date and bp.target_date > (current_date - interval '139 day'))
),

/* segments as (
--segments section of query gives actual units available for each target date and snapshot date, therefore allowing us to establish the number of available nights by snapshot date, target date, city and property size
SELECT
    o.snapshot_date,
    o.target_date,
    o.city,
    case when o.br_count in ('0','1','2','3') then to_char(br_count) else '4+' end as property_size, --br-counts recorded in this table as 0-6 so needed to make it all aligned
    count(distinct case when o.day_available = true then o.unit_id else null end) as available_units_t0,
    lead(available_units_t0,7) over (partition by city, property_size, target_date order by snapshot_date asc) as available_units_f7,
    lead(available_units_t0,14) over (partition by city, property_size, target_date order by snapshot_date asc) as available_units_f14,
    lead(available_units_t0,28) over (partition by city, property_size, target_date order by snapshot_date asc) as available_units_f28
    --    final available nights??
FROM {{source('rmp_rds_sync', 'occupancy_snapshots')}} o
WHERE 1=1
    and (current_date > o.snapshot_date and o.snapshot_date > (current_date - interval '140 day'))
    and ((current_date + interval '126 day') > o.target_date and o.target_date > (current_date - interval '139 day'))
GROUP BY 1,2,3,4
),*/

--3 segments sections of query gives actual units available for each target date and snapshot date, therefore allowing us to establish the number of available nights by snapshot date, target date, city and property size
a_segments as
(SELECT
    o.snapshot_date,
    o.target_date,
    o.city,
    -- o.unit_id,
    o.building_id,
    case when o.br_count in ('0','1','2','3') then to_char(br_count) else '4+' end as property_size, --br-counts recorded in this table as 0-6 so needed to make it all aligned
    count(distinct case when o.day_available = true then o.unit_id else null end) as available_units_t0,
    lag(available_units_t0,7) over (partition by building_id, city, property_size, target_date order by snapshot_date asc) as available_units_t7,
    lag(available_units_t0,14) over (partition by building_id, city, property_size, target_date order by snapshot_date asc) as available_units_t14,
    lag(available_units_t0,28) over (partition by building_id, city, property_size, target_date order by snapshot_date asc) as available_units_t28
FROM {{source('rmp_rds_sync', 'occupancy_snapshots')}} o
WHERE 1=1
    and (current_date > o.snapshot_date and o.snapshot_date > (current_date - interval '140 day'))
    and ((current_date + interval '126 day') > o.target_date and o.target_date > (current_date - interval '139 day'))
GROUP BY 1,2,3,4,5
),

b_segments as
(
SELECT
    snapshot_date,
    target_date,
    city,
    -- unit_id,
    building_id,
    Property_size,
    available_units_t0 as final_available_units --units that were available at the target date
FROM a_segments
WHERE target_date = snapshot_date
),

segments as
(
SELECT
    snapshot_date,
    target_date,
    city,
    -- unit_id,
    building_id,
    Property_size,
    available_units_t0,
    available_units_t7,
    available_units_t14,
    available_units_t28,
    final_available_units
FROM a_segments
LEFT JOIN b_segments
USING (building_id, target_date,city,property_size) --only need to join on target date and snapshot date as the final available units is based on the target date not the snapshot date
),

expected_bookings as (
--looks at expected (forward looking) metrics infront of the snapshot date
--EB section of query allows us to establsih the expected booked nights that have been accumulated between snapshot date and fx days // and also to give total expected nights for the target date based on performance at that snapshot date
--We've calculated these metrics by doing the following;
--Expected booked nights - this is the gain in booked nights between the snapshot date and +7,+14 or +28 days after the snapshot date for a specific target date. Calculated by pickup x available units
--Total expected nights - this the the total booked nights expected for the target date based on todays snapshot date and in +7,+14 and +28 snapshot dates ime.
--By having the f7,f14 and f28 forward looking expectation metrics it will allow us to later compare for past dates what actually happened vs what we expected to happen at different stages. So we can assess at what stage were we closest to the actual result, therefore giving more accurate guidance for our RM team and their strategy
SELECT
    --s.unit_id,
    s.building_id,
    bc.city,
    bc.property_size,
    bc.snapshot_date,
    bc.target_date,
    bc.final_occupancy as final_occupancy_per_building,
    bc.occupancy_t_0 as occupancy_t0_per_building,
    bc.occupancy_t_7 as occupancy_t7_per_building,
    bc.occupancy_t_14 as occupancy_t14_per_building,
    bc.occupancy_t_28 as occupancy_t28_per_building,
    bc.total_pickup as total_pickup_per_building,
    bc.pickup_t7 as pickup_t7_per_building,
    bc.pickup_t14 as pickup_t14_per_building,
    bc.pickup_t28 as pickup_t28_per_building,
    s.available_units_t0,
    s.available_units_t7,
    s.available_units_t14,
    s.available_units_t28,
    s.final_available_units,
    (pickup_t7_per_building*s.available_units_t7) as expected_pickedup_booked_nights_t7, --gain in booked nights between the snapshot date and +7 days for a specific target date
    (pickup_t14_per_building*s.available_units_t14) as expected_pickedup_booked_nights_t14,
    (pickup_t28_per_building*s.available_units_t28) as expected_pickedup_booked_nights_t28,
    (total_pickup_per_building*s.final_available_units) as expected_pickedup_booked_nights_total,--gain in booked nights between the snapshot date and target date
    (occupancy_t0_per_building*s.available_units_t0) as total_expected_nights_t0, --total expected booked nights up until the snapshot date for a specific target date
    (occupancy_t7_per_building*s.available_units_t7) as total_expected_nights_t7, --total expected booked nights up until the (snapshot date +7 days) for a specific target date
    (occupancy_t14_per_building*s.available_units_t14) as total_expected_nights_t14,
    (occupancy_t28_per_building*s.available_units_t28) as total_expected_nights_t28,
    (final_occupancy_per_building*s.final_available_units) as total_expected_nights_total --total expected booked nights at the target date
FROM booking_curve bc
JOIN segments s
USING (city,target_date,snapshot_date,property_size)
),

a_booked_adr as (
--BA section of query contains the "what actually happened" data to use as a comparison against the expectation metrics
--Establishes the room revenue, booked nights, available nights, OR, ADR and RevPAR for a specific snapshot date and target date and also for +7,+14,+28 shapshot dates
--OR,ADR,RevPAR will be fine in tableau at this level of granularity but if we need to aggregate then core metrics of rev, booked nights and available nights will be used to calculate again to avoid average weight issues
--Discussion point - is it okay to use economics daily to get "booked" data this way?
--first adr query selects t0,f7,f14 and f28 metrics
SELECT
    --b.unit_id,
    b.building_id,
    b.city,
    b.property_size,
    b.target_date,
    b.snapshot_date,
    sum(d.room_rev) actual_total_room_rev_t0,
    lag(actual_total_room_rev_t0,7) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_room_rev_t7,
    lag(actual_total_room_rev_t0,14) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_room_rev_t14,
    lag(actual_total_room_rev_t0,28) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_room_rev_t28,
    sum(total_days_booked) actual_total_booked_nights_t0,
    lag(actual_total_booked_nights_t0,7) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_booked_nights_t7,
    lag(actual_total_booked_nights_t0,14) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_booked_nights_t14,
    lag(actual_total_booked_nights_t0,28) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_booked_nights_t28,
    sum(total_days_available) actual_total_available_nights_t0, --will be the same as expected available nights as both sourced from same table
    lag(actual_total_available_nights_t0,7) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_available_nights_t7,
    lag(actual_total_available_nights_t0,14) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_available_nights_t14,
    lag(actual_total_available_nights_t0,28) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_total_available_nights_t28,

    div0(actual_total_booked_nights_t0,actual_total_available_nights_t0) as actual_or_t0,
    lag(actual_or_t0,7) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_or_t7,
    lag(actual_or_t0,14) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_or_t14,
    lag(actual_or_t0,28) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_or_t28,

    div0(actual_total_room_rev_t0,actual_total_booked_nights_t0) as actual_adr_t0,
    lag(actual_adr_t0,7) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_adr_t7,
    lag(actual_adr_t0,14) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_adr_t14,
    lag(actual_adr_t0,28) over (partition by b.building_id, b.city, b.property_size, b.target_date order by b.snapshot_date asc) as actual_adr_t28,
    actual_or_t0*actual_adr_t0 as actual_revpar_t0,
    actual_or_t7*actual_adr_t7 as actual_revpar_t7,
    actual_or_t14*actual_adr_t14 as actual_revpar_t14,
    actual_or_t28*actual_adr_t28 as actual_revpar_t28
FROM
(   SELECT
        o.building_id,
        o.target_date,
        o.snapshot_date,
        o.city,
        o.unit_id,
        case when o.br_count in ('0','1','2','3') then to_char(br_count) else '4+' end as property_size,
        count(distinct case when o.day_available = true then o.unit_id else null end) as total_days_available,
        count(distinct case when o.day_booked = true then o.unit_id else null end) as total_days_booked
    FROM {{source('rmp_rds_sync', 'occupancy_snapshots')}} o
    WHERE 1=1
        and (current_date > snapshot_date and snapshot_date > (current_date - interval '140 day'))
        and ((current_date + interval '126 day') > target_date and target_date > (current_date - interval '139 day'))
    GROUP BY 1,2,3,4,5,6) b
JOIN {{source('cdm_snapshots', 'agg_unit_economics_daily_snapshots')}} d
ON d.unit_id = b.unit_id and d.date = b.target_date and d.snapshot_date = b.snapshot_date
GROUP BY 1,2,3,4,5
),

b_booked_adr as
(--second adr query selects final metrics when snapshot date = target date to see what the final expectation of performance was for a target date
SELECT
    --unit_id,
    building_id,
    snapshot_date,
    target_date,
    city,
    Property_size,
    actual_total_room_rev_t0 as final_actual_total_room_rev,
    actual_total_booked_nights_t0 as final_actual_total_booked_nights,
    actual_total_available_nights_t0 as final_actual_total_available_nights,
    actual_or_t0 as final_actual_or,
    actual_adr_t0 as final_actual_adr,
    actual_revpar_t0 as final_actual_revpar
FROM a_booked_adr
WHERE target_date = snapshot_date
),

booked_adr as
(SELECT
    --combines previous 2 queries - could be added in together in the final query instead, but breaking out here makes it easier to qc
    --unit_id,
    building_id,
    city,
    property_size,
    target_date,
    snapshot_date,
    actual_total_room_rev_t0,
    actual_total_room_rev_t7,
    actual_total_room_rev_t14,
    actual_total_room_rev_t28,
    final_actual_total_room_rev,
    actual_total_booked_nights_t0,
    actual_total_booked_nights_t7,
    actual_total_booked_nights_t14,
    actual_total_booked_nights_t28,
    final_actual_total_booked_nights,
    actual_total_available_nights_t0,
    actual_total_available_nights_t7,
    actual_total_available_nights_t14,
    actual_total_available_nights_t28,
    final_actual_total_available_nights,
    actual_or_t0,
    actual_or_t7,
    actual_or_t14,
    actual_or_t28,
    final_actual_or,
    actual_adr_t0,
    actual_adr_t7,
    actual_adr_t14,
    actual_adr_t28,
    final_actual_adr,
    actual_revpar_t0,
    actual_revpar_t7,
    actual_revpar_t14,
    actual_revpar_t28,
    final_actual_revpar
FROM a_booked_adr
LEFT JOIN b_booked_adr
USING (building_id, city,target_date,property_size)
),

output_data as
(
SELECT
    date_trunc('week',eb.target_date) wc_target_date,
    date_trunc('week',eb.snapshot_date) wc_snapshot_date,
    --eb.unit_id,
    eb.building_id,
    eb.city,
    case when upper(r.world_region) in ('EMEA','LATIN AMERICA') then r.region else concat(r.world_region,' - ',r.region) end region,
    eb.property_size,
    eb.snapshot_date,
    eb.target_date,
    cast(datediff('day',snapshot_date,target_date) as integer) as dba,
    concat('f',datediff('day',snapshot_date,target_date)) as dba_bucket,
    --expected
    eb.final_occupancy_per_building as expected_final_occupancy,
    eb.occupancy_t0_per_building as expected_occupancy_t_0,
    eb.occupancy_t7_per_building as expected_occupancy_t_7,
    eb.occupancy_t14_per_building as expected_occupancy_t_14,
    eb.occupancy_t28_per_building as expected_occupancy_t_28,
    eb.total_pickup_per_building as expected_total_pickup,
    eb.pickup_t7_per_building as expected_pickup_t7,
    eb.pickup_t14_per_building as expected_pickup_t14,
    eb.pickup_t28_per_building as expected_pickup_t28,
    eb.expected_pickedup_booked_nights_t7, --accumulated booked nights between snapshot date and fx days
    eb.expected_pickedup_booked_nights_t14,
    eb.expected_pickedup_booked_nights_t28,
    eb.expected_pickedup_booked_nights_total, --accumulated booked nights until target date
    eb.total_expected_nights_t0,--total expected booked nights by the snapshot date
    eb.total_expected_nights_t7, --total expected booked nights for that target date by fx days time
    eb.total_expected_nights_t14,
    eb.total_expected_nights_t28,
    eb.total_expected_nights_total, --total expected booked nights by the target date
    --actual --available for past dates only
    eb.available_units_t0,
    eb.available_units_t7,
    eb.available_units_t14,
    eb.available_units_t28,
    eb.final_available_units as available_units_total,
    b.actual_total_room_rev_t0,--what actually happened on the snapshot date
    b.actual_total_room_rev_t7,
    b.actual_total_room_rev_t14,
    b.actual_total_room_rev_t28,
    b.final_actual_total_room_rev as actual_total_room_rev_total,--final result at the target date
    b.actual_total_booked_nights_t0,--what actually happened on the snapshot date
    b.actual_total_booked_nights_t7,
    b.actual_total_booked_nights_t14,
    b.actual_total_booked_nights_t28,
    b.final_actual_total_booked_nights as actual_total_booked_nights_total,--final result at the target date
    b.actual_total_available_nights_t0,--what actually happened on the snapshot date
    b.actual_total_available_nights_t7,
    b.actual_total_available_nights_t14,
    b.actual_total_available_nights_t28,
    b.final_actual_total_available_nights as actual_total_available_nights_total --final result at the target date
FROM expected_bookings eb
INNER JOIN booked_adr b USING (building_id,city,target_date,snapshot_date,property_size)
LEFT JOIN {{source('rmp_db', 'wpr_dashboard_regions')}} r using (city)
),

max_snapdate as
(SELECT
    max(snapshot_date) as snapshot_date,
    building_id,
    city,
    property_size,
    target_date
FROM output_data
GROUP BY 2,3,4,5)

SELECT *
FROM output_data
INNER JOIN max_snapdate
USING (snapshot_date, building_id, city, property_size, target_date)