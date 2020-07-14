WITH booking_curve as
(
SELECT
    bp.city,
    bp.city_id,
    bp.property_size,
    bp.target_date,
    bp.snapshot_date,
    yoy.yoy_percent_change,
    case when (yoy.yoy_percent_change * 100) < 0 then -1 * sqrt(abs(yoy.yoy_percent_change * 100))/100 else sqrt(yoy.yoy_percent_change * 100)/100 end as adjustment,
    case when t.occ_rate + adjustment <.5 then .5 when t.occ_rate + adjustment >1 then 1 else t.occ_rate + adjustment end as adjusted_final_occupancy,
    bp.booking_pct * adjusted_final_occupancy as occupancy
FROM {{rmp_db}}.rm_platform.covid_booking_progress bp
JOIN {{rmp_db}}.rm_platform.target_occ_rate t USING (city_id, property_size, target_date)
JOIN (
        SELECT
            snapshot_date,
            target_date,
            case when city = 'New York' then 'New York City' when city = 'Washington' then 'Washington D.C.' else city end as city,
            yoy_percent_change,
            case when bedroom_count < 3 then to_char(bedroom_count) when bedroom_count = 3 then '3+' end as property_size
        FROM {{rmp_db}}.rm_platform.yoy_airdna_occupancy_change

     ) yoy  USING (city, snapshot_date, target_date, property_size)
),


unit_occupancy as
(
SELECT
    unit_id,
    building_id,
    city,
    city_id,
    neighborhood,
    neighborhood_id,
    (case when br_count < 3 then to_char(br_count) else '3+' end) as property_size,
    target_date,
    (target_date - dba)::date as snapshot_date,
    dba,
    occupancy_t_0 as booked,
    availability_t_0 as available
FROM {{rmp_db}}.rm_platform.unit_occupancy_calendar
WHERE data_freshness = (SELECT max(data_freshness) as data_freshness FROM {{rmp_db}}.rm_platform.unit_occupancy_calendar)
),


unit_occupancy_filtered as
(
SELECT
    uo.*
FROM unit_occupancy uo
JOIN prod_repl.core_data_models.agg_unit_economics_daily e ON (uo.unit_id = e.unit_id)
WHERE
    e.date = current_date
    and e.days_on_str - datediff('day',current_date, snapshot_date) > 90
),


segment_occupancy as
(
SELECT
    building_id,
    city,
    city_id,
    property_size,
    count(distinct unit_id) as num_units,
    target_date,
    snapshot_date,
    dba,
    sum(booked) as booked,
    sum(available) as available,
    case when sum(available) = 0 then 0 else sum(booked) / sum(available) end as occupancy --added to remove division by zero error
FROM unit_occupancy_filtered
GROUP BY
    building_id,
    city,
    city_id,
    property_size,
    target_date,
    snapshot_date,
    dba
),


actual_vs_target as
(
SELECT
    building_id,
    city,
    city_id,
    property_size,
    num_units,
    target_date,
    snapshot_date,
    dba,
    so.occupancy as actual_occupancy,
    bc.occupancy as target_occupancy
FROM booking_curve bc
JOIN segment_occupancy so USING (city, city_id, property_size, target_date, snapshot_date)
),


segment_scores as
(
SELECT
    building_id,
    city,
    city_id,
    property_size,
    num_units,
    target_date,
    snapshot_date,
    dba,
    actual_occupancy - target_occupancy as occ_dev,
    booking_pct -- original was "weight" based on the "rm_platform.health_score_weights" table. Changed to BOOKING_PCT based on the new "RM_PLATFORM"."RM_PLATFORM"."COVID_BOOKING_PROGRESS" table
FROM actual_vs_target
JOIN (SELECT city,property_size, target_date, snapshot_date, datediff('day', snapshot_date, target_date) as dba, booking_pct
      FROM {{rmp_db}}.rm_platform.covid_booking_progress) USING (city, property_size, target_date, snapshot_date, dba)
)

SELECT *, current_timestamp::timestamp_ntz as updated_at
FROM segment_scores
