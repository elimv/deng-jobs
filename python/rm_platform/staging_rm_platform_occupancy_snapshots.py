import os
from sonder_snowflake import SonderSnowflake
from util import Util

LOG = Util.get_logger(__name__)

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    LOG.info(output)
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

count_prod_sync_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.inquiries''')
prod_sync_inquiries_count = count_prod_sync_inquiries.fetchone()

count_prod_sync_lease_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.lease_inquiries''')
prod_sync_lease_inquiries_count = count_prod_sync_lease_inquiries.fetchone()

count_prod_sync_internal_holds = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.internal_holds''')
prod_sync_internal_holds_count = count_prod_sync_internal_holds.fetchone()

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_prod_sync_cities = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.cities''')
prod_sync_cities_count = count_prod_sync_cities.fetchone()

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

record_count_check = dwh_date_util_count[0] * prod_sync_inquiries_count[0] * prod_sync_lease_inquiries_count[0] * prod_sync_internal_holds_count[0] * prod_sync_units_count[0] * prod_sync_cities_count[0] * rmp_active_units_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'occupancy_snapshots_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    LOG.info("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'occupancy_snapshots_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    LOG.info("staging table populated...")

    LOG.info("deleting CURRENT_DATE records from rm_platform_staging.rm_platform.occupancy_snapshots ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'occupancy_snapshots_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    LOG.info("inserting records from staging table to rm_platform_staging.rm_platform.occupancy_snapshots ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'occupancy_snapshots_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    LOG.info("records updated rm_platform_staging.rm_platform.occupancy_snapshots ...")

    LOG.info("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'occupancy_snapshots_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)

LOG.info("completed rm_platform_staging.rm_platform.occupancy_snapshots update")