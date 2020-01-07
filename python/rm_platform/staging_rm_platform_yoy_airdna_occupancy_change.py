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

count_airdna_properties = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_properties_new_latest''')
airdna_properties_count = count_airdna_properties.fetchone()

count_airdna_calendars = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_calendars_new_latest''')
airdna_calendars_count = count_airdna_calendars.fetchone()

count_airdna_historic_bookings = RMP_STG.execute('''select count(*) as count from dwh.airdna.historic_bookings''')
airdna_historic_bookings_count = count_airdna_historic_bookings.fetchone()

count_airdna_prop = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_properties''')
airdna_prop_count = count_airdna_prop.fetchone()

record_count_check = airdna_properties_count[0] * airdna_calendars_count[0] * airdna_historic_bookings_count[0] * airdna_prop_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'yoy_airdna_occupancy_change_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    LOG.info("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'yoy_airdna_occupancy_change_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    LOG.info("staging table populated...")

    LOG.info("deleting records from rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'yoy_airdna_occupancy_change_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    LOG.info("inserting records from staging table to rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'yoy_airdna_occupancy_change_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    LOG.info("records updated rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")

    LOG.info("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'yoy_airdna_occupancy_change_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)

LOG.info("completed rm_platform_staging.rm_platform.yoy_airdna_occupancy_change update")