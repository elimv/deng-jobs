import os
from sonder_snowflake import SonderSnowflake

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    print(output)
    return output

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

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'unit_occupancy_calendar_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    print("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'unit_occupancy_calendar_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.unit_occupancy_calendar ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'unit_occupancy_calendar_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    print("inserting records from staging table to rm_platform_staging.rm_platform.unit_occupancy_calendar ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'unit_occupancy_calendar_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    print("records updated rm_platform_staging.rm_platform.unit_occupancy_calendar ...")

    print("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'unit_occupancy_calendar_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)

print("completed rm_platform_staging.rm_platform.unit_occupancy_calendar update...")

print("deleting older records from OCCUPANCY_SNAPSHOTS , retention period = 21 days ...")
RMP_STG.execute('''
delete from rm_platform_staging.rm_platform.occupancy_snapshots where snapshot_date < dateadd(day, -21, current_date) ;
''')
print("completed deletion OCCUPANCY_SNAPSHOTS per retention period")