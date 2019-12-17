import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_dwh_date_util = RMP_STG.execute('''select count(*) as count from dwh.utils.dates''')
dwh_date_util_count = count_dwh_date_util.fetchone()

count_rmp_occ_snapshot = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.occupancy_snapshots''')
rmp_occ_snapshot_count = count_rmp_occ_snapshot.fetchone()

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

record_count_check = dwh_date_util_count[0] * rmp_occ_snapshot_count[0] * rmp_active_units_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.unit_occupancy_calendar as 
    (select * from rm_platform_staging.rm_platform.unit_occupancy_calendar where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.unit_occupancy_calendar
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
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.unit_occupancy_calendar ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.unit_occupancy_calendar where 1=1 ;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.unit_occupancy_calendar ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.unit_occupancy_calendar
    (
    select
        target_date,
        dba,
        unit_id,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        internal_ref,
        occupancy_t_0,
        availability_t_0,
        occupancy_t_1,
        availability_t_1,
        occupancy_t_2,
        availability_t_2,
        occupancy_t_3,
        availability_t_3,
        occupancy_t_7,
        availability_t_7,
        occupancy_t_14,
        availability_t_14,
        data_freshness
    from dwh.staging.unit_occupancy_calendar
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.unit_occupancy_calendar ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.unit_occupancy_calendar where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.unit_occupancy_calendar update...")

print("deleting older records from OCCUPANCY_SNAPSHOTS , retention period = 21 days ...")
RMP_STG.execute('''
delete from rm_platform_staging.rm_platform.occupancy_snapshots where snapshot_date < dateadd(day, -21, current_date) ;
''')
print("completed deletion OCCUPANCY_SNAPSHOTS per retention period")