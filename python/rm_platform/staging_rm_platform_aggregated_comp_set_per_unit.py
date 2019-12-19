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

count_rmp_competitive_set = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_set''')
rmp_competitive_set_count = count_rmp_competitive_set.fetchone()

count_rmp_competitive_calendars = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_calendars''')
rmp_competitive_calendars_count = count_rmp_competitive_calendars.fetchone()

count_flatbook_derived_units = RMP_STG.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()

count_prod_sync_date_pricings = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.date_pricings''')
prod_sync_date_pricings_count = count_prod_sync_date_pricings.fetchone()

count_rmp_unit_occ_calendar = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.unit_occupancy_calendar''')
rmp_unit_occ_calendar_count = count_rmp_unit_occ_calendar.fetchone()

record_count_check = rmp_competitive_set_count[0] * rmp_competitive_calendars_count[0] * flatbook_derived_units_count[0] * prod_sync_date_pricings_count[0] * rmp_unit_occ_calendar_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    create_staging_0_2 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_0_2.sql')
    sql_create_staging_0_2 = _read_file(dir_path, create_staging_0_2)
    RMP_STG.execute(sql_create_staging_0_2)
    create_staging_0_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_0_3.sql')
    sql_create_staging_0_3 = _read_file(dir_path, create_staging_0_3)
    RMP_STG.execute(sql_create_staging_0_3)
    create_staging_0_5 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_0_5.sql')
    sql_create_staging_0_5 = _read_file(dir_path, create_staging_0_5)
    RMP_STG.execute(sql_create_staging_0_5)
    create_staging_0_75 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_0_75.sql')
    sql_create_staging_0_75 = _read_file(dir_path, create_staging_0_75)
    RMP_STG.execute(sql_create_staging_0_75)
    create_staging_1 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_1.sql')
    sql_create_staging_1 = _read_file(dir_path, create_staging_1)
    RMP_STG.execute(sql_create_staging_1)
    create_staging_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_3.sql')
    sql_create_staging_3 = _read_file(dir_path, create_staging_3)
    RMP_STG.execute(sql_create_staging_3)
    create_staging_1000 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_create_staging_1000.sql')
    sql_create_staging_1000 = _read_file(dir_path, create_staging_1000)
    RMP_STG.execute(sql_create_staging_1000)
    print("staging tables created...")

    insert_staging_0_2 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_0_2.sql')
    sql_insert_staging_0_2 = _read_file(dir_path, insert_staging_0_2)
    RMP_STG.execute(sql_insert_staging_0_2)
    print("staging table populated for 0.2 miles distance threshold...")

    insert_staging_0_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_0_3.sql')
    sql_insert_staging_0_3 = _read_file(dir_path, insert_staging_0_3)
    RMP_STG.execute(sql_insert_staging_0_3)
    print("staging table populated for 0.3 miles distance threshold...")

    insert_staging_0_5 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_0_5.sql')
    sql_insert_staging_0_5 = _read_file(dir_path, insert_staging_0_5)
    RMP_STG.execute(sql_insert_staging_0_5)
    print("staging table populated for 0.5 miles distance threshold...")

    insert_staging_0_75 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_0_75.sql')
    sql_insert_staging_0_75 = _read_file(dir_path, insert_staging_0_75)
    RMP_STG.execute(sql_insert_staging_0_75)
    print("staging table populated for 0.75 miles distance threshold...")

    insert_staging_1 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_1.sql')
    sql_insert_staging_1 = _read_file(dir_path, insert_staging_1)
    RMP_STG.execute(sql_insert_staging_1)
    print("staging table populated for 1 miles distance threshold...")

    insert_staging_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_3.sql')
    sql_insert_staging_3 = _read_file(dir_path, insert_staging_3)
    RMP_STG.execute(sql_insert_staging_3)
    print("staging table populated for 3 miles distance threshold...")

    insert_staging_1000 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging_1000.sql')
    sql_insert_staging_1000 = _read_file(dir_path, insert_staging_1000)
    RMP_STG.execute(sql_insert_staging_1000)
    print("staging table populated for 1000 miles distance threshold...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    print("consolidated staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    print("inserting records from consolidated staging table to rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    print("records updated rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")

    print("deleting staging tables...")
    delete_staging_0_2 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_0_2.sql')
    sql_delete_staging_0_2 = _read_file(dir_path, delete_staging_0_2)
    RMP_STG.execute(sql_delete_staging_0_2)
    delete_staging_0_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_0_3.sql')
    sql_delete_staging_0_3 = _read_file(dir_path, delete_staging_0_3)
    RMP_STG.execute(sql_delete_staging_0_3)
    delete_staging_0_5 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_0_5.sql')
    sql_delete_staging_0_5 = _read_file(dir_path, delete_staging_0_5)
    RMP_STG.execute(sql_delete_staging_0_5)
    delete_staging_0_75 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_0_75.sql')
    sql_delete_staging_0_75 = _read_file(dir_path, delete_staging_0_75)
    RMP_STG.execute(sql_delete_staging_0_75)
    delete_staging_1 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_1.sql')
    sql_delete_staging_1 = _read_file(dir_path, delete_staging_1)
    RMP_STG.execute(sql_delete_staging_1)
    delete_staging_3 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_3.sql')
    sql_delete_staging_3 = _read_file(dir_path, delete_staging_3)
    RMP_STG.execute(sql_delete_staging_3)
    delete_staging_1000 = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging_1000.sql')
    sql_delete_staging_1000 = _read_file(dir_path, delete_staging_1000)
    RMP_STG.execute(sql_delete_staging_1000)
    delete_staging = os.path.join(os.path.dirname(__file__), 'aggregated_comp_set_per_unit_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)
    print("all staging tables truncated...")

print("completed rm_platform_staging.rm_platform.aggregated_comp_set_per_unit update")