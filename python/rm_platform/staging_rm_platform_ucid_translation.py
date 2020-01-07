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

count_rmp_competitive_set = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_set''')
rmp_competitive_set_count = count_rmp_competitive_set.fetchone()

record_count_check = rmp_competitive_set_count[0]

dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"

if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_create_staging.sql')
    sql_create_staging = _read_file(dir_path, create_staging)
    RMP_STG.execute(sql_create_staging)
    LOG.info("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_insert_staging.sql')
    sql_insert_staging = _read_file(dir_path, insert_staging)
    RMP_STG.execute(sql_insert_staging)
    LOG.info("staging table populated...")

    LOG.info("deleting records from rm_platform_staging.rm_platform.ucid_translation ...")
    truncate_rmp_stg = os.path.join(os.path.dirname(__file__), 'ucid_translation_truncate_rmp_stg.sql')
    sql_truncate_rmp_stg = _read_file(dir_path, truncate_rmp_stg)
    RMP_STG.execute(sql_truncate_rmp_stg)

    LOG.info("inserting records from staging table to rm_platform_staging.rm_platform.ucid_translation ...")
    load_rmp_stg = os.path.join(os.path.dirname(__file__), 'ucid_translation_load_rmp_stg.sql')
    sql_load_rmp_stg = _read_file(dir_path, load_rmp_stg)
    RMP_STG.execute(sql_load_rmp_stg)

    LOG.info("records updated rm_platform_staging.rm_platform.ucid_translation ...")

    LOG.info("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_delete_staging.sql')
    sql_delete_staging = _read_file(dir_path, delete_staging)
    RMP_STG.execute(sql_delete_staging)

LOG.info("completed rm_platform_staging.rm_platform.ucid_translation update")