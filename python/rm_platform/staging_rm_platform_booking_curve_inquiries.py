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

count_prod_sync_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.inquiries''')
prod_sync_inquiries_count = count_prod_sync_inquiries.fetchone()

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

record_count_check = prod_sync_inquiries_count[0] * prod_sync_units_count[0] * rmp_active_units_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'booking_curve_inquiries_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    print("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'booking_curve_inquiries_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.booking_curve_inquiries ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'booking_curve_inquiries_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    print("inserting records from staging table to rm_platform_staging.rm_platform.booking_curve_inquiries ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'booking_curve_inquiries_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    print("records updated rm_platform_staging.rm_platform.booking_curve_inquiries ...")

    print("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'booking_curve_inquiries_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)

print("completed rm_platform_staging.rm_platform.booking_curve_inquiries update")