    insert into dwh_dev.staging.unit_occupancy_calendar
    (
    SELECT
        date_list.target_date,
        date_list.dba,
        date_list.unit_id,
        active_units.building_id,
        active_units.neighborhood,
        active_units.neighborhood_id,
        active_units.city,
        active_units.city_id,
        active_units.br_count,
        active_units.internal_ref,
        coalesce(occupancy_t_0, 0) AS occupancy_t_0,
        coalesce(availability_t_0, 1) AS availability_t_0,
        coalesce(occupancy_t_1, 0) AS occupancy_t_1,
        coalesce(availability_t_1, 1) AS availability_t_1,
        coalesce(occupancy_t_2, 0) AS occupancy_t_2,
        coalesce(availability_t_2, 1) AS availability_t_2,
        coalesce(occupancy_t_3, 0) AS occupancy_t_3,
        coalesce(availability_t_3, 1) AS availability_t_3,
        coalesce(occupancy_t_7, 0) AS occupancy_t_7,
        coalesce(availability_t_7, 1) AS availability_t_7,
        coalesce(occupancy_t_14, 0) AS occupancy_t_14,
        coalesce(availability_t_14, 1) AS availability_t_14,
        data_freshness
    FROM (
          SELECT dt AS target_date, datediff(day, current_date, target_date) as dba, unit_id
          FROM dwh.utils.dates CROSS JOIN rm_platform_staging.rm_platform.active_units
          WHERE dt  >= current_date AND dt <= dateadd(day, 365+15, current_date)
          ) as date_list
    LEFT JOIN
    (SELECT
        unit_id,
        target_date,
        SUM(CASE WHEN snapshot_date = current_date THEN day_booked::int ELSE NULL END) AS occupancy_t_0,
        SUM(CASE WHEN snapshot_date = current_date THEN day_available::int ELSE NULL END) AS availability_t_0,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 1 THEN day_booked::int ELSE NULL END) AS occupancy_t_1,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 1 THEN day_available::int ELSE NULL END) AS availability_t_1,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 2 THEN day_booked::int ELSE NULL END) AS occupancy_t_2,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 2 THEN day_available::int ELSE NULL END) AS availability_t_2,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 3 THEN day_booked::int ELSE NULL END) AS occupancy_t_3,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 3 THEN day_available::int ELSE NULL END) AS availability_t_3,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 7 THEN day_booked::int ELSE NULL END) AS occupancy_t_7,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 7 THEN day_available::int ELSE NULL END) AS availability_t_7,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 14 THEN day_booked::int ELSE NULL END) AS occupancy_t_14,
        SUM(CASE WHEN datediff(day, snapshot_date, current_date) = 14 THEN day_available::int ELSE NULL END) AS availability_t_14,
        MAX(snapshot_date) as data_freshness
    FROM rm_platform_staging.rm_platform.occupancy_snapshots
    GROUP BY
        unit_id,
        target_date) AS occupancies ON date_list.unit_id = occupancies.unit_id AND date_list.target_date = occupancies.target_date
    JOIN rm_platform_staging.rm_platform.active_units ON date_list.unit_id = active_units.unit_id
    )