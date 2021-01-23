SELECT
    building_id,
    city,
    city_id,
    property_size,
    max(num_units) as num_units,
    sqrt(sum((power(occ_dev, 2) * bc_pacing_to_use))) as score,
    snapshot_date,
    current_timestamp::timestamp_ntz as updated_at
FROM {{rmp_db}}.rm_platform.hsbdc_staging
JOIN (
            SELECT
                 city
                ,property_size
                ,city_id
                ,target_date
                ,snapshot_date
                ,round(booking_pct,4)
                ,round(lag(booking_pct,1) over (partition by city, property_size, target_date order by city, property_size, target_date, snapshot_date),4) as booking_pct_before
                ,round(booking_pct - booking_pct_before,4) as bc_pacing_final
                ,case when bc_pacing_final is null then 0 else bc_pacing_final end as bc_pacing_to_use
                ,datediff('day', snapshot_date, target_date) as dba
            FROM {{rmp_db}}.rm_platform.covid_booking_progress
      ) USING (city, property_size, snapshot_date, dba)
WHERE snapshot_date::date = current_timestamp::date and
      updated_at::date = (select max(updated_at::date) from {{rmp_db}}.rm_platform.hsbdc_staging)
GROUP BY
    building_id,
    city,
    city_id,
    property_size,
    snapshot_date
ORDER BY
    city,
    building_id,
    property_size,
    snapshot_date
