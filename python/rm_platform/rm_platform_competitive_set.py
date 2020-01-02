import os
from sonder_snowflake import SonderSnowflake

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    print(output)
    return output

RMP = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform',
                      schema='rm_platform')

count_airdna_properties = RMP.execute('''select count(*) as count from dwh.airdna.daily_properties_new_latest''')
airdna_properties_count = count_airdna_properties.fetchone()

count_rmp_active_units = RMP.execute('''select count(*) as count from rm_platform.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

count_prod_sync_units = RMP.execute('''select count(*) as count from rm_platform.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_flatbook_derived_units = RMP.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()

record_count_check = airdna_properties_count[0] * rmp_active_units_count[0] * prod_sync_units_count[0] * flatbook_derived_units_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'competitive_set_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP.execute(sql_create_staging)
    print("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'competitive_set_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP.execute(sql_insert_staging)
    print("staging table populated...")

    print("deleting records from rm_platform.rm_platform.competitive_set ...")
    truncate_rmp_prod = os.path.join(os.path.dirname(__file__), 'competitive_set_truncate_rmp.sql')
    sql_truncate_rmp_prod = _read_file(dir_path, truncate_rmp_prod)
    RMP.execute(sql_truncate_rmp_prod)

    print("inserting records from staging table to rm_platform.rm_platform.competitive_set ...")
    load_rmp_prod = os.path.join(os.path.dirname(__file__), 'competitive_set_load_rmp.sql')
    sql_load_rmp_prod = _read_file(dir_path, load_rmp_prod)
    RMP.execute(sql_load_rmp_prod)

    print("records updated rm_platform.rm_platform.competitive_set ...")

    print("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'competitive_set_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP.execute(sql_delete_staging)

print("completed rm_platform.rm_platform.competitive_set update")