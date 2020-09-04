import os
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
import jinja2

LOG = Util.get_logger(__name__)
rmp_db = str(os.getenv('RMP_DB'))
dwh_db = str(os.getenv('DWH_DB'))
prod_repl_db = str(os.getenv('PROD_REPL_DB'))


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


RMP = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform',
                      schema='rm_platform')

count_rmp_competitive_set = RMP.execute('''select count(*) as count from rm_platform.rm_platform.competitive_set''')
rmp_competitive_set_count = count_rmp_competitive_set.fetchone()
record_count_check = rmp_competitive_set_count[0]
dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries"


if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_create_staging.sql')
    sql_create_staging = jinja2.Template(_read_file(dir_path, create_staging)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_create_staging)
    LOG.info("staging table created...")

    insert_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_insert_staging.sql')
    sql_insert_staging = jinja2.Template(_read_file(dir_path, insert_staging)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_insert_staging)
    LOG.info("staging table populated...")

    LOG.info("deleting records from " + str(rmp_db) + ".rm_platform.ucid_translation ...")
    truncate_rmp_prod = os.path.join(os.path.dirname(__file__), 'ucid_translation_truncate_rmp.sql')
    sql_truncate_rmp_prod = jinja2.Template(_read_file(dir_path, truncate_rmp_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_truncate_rmp_prod)

    LOG.info("inserting records from staging table to " + str(rmp_db) + ".rm_platform.ucid_translation ...")
    load_rmp_prod = os.path.join(os.path.dirname(__file__), 'ucid_translation_load_rmp.sql')
    sql_load_rmp_prod = jinja2.Template(_read_file(dir_path, load_rmp_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_load_rmp_prod)

    LOG.info("records updated " + str(rmp_db) + ".rm_platform.ucid_translation ...")

    LOG.info("deleting staging table...")
    delete_staging = os.path.join(os.path.dirname(__file__), 'ucid_translation_delete_staging.sql')
    sql_delete_staging = jinja2.Template(_read_file(dir_path, delete_staging)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_delete_staging)

LOG.info("completed " + str(rmp_db) + ".rm_platform.ucid_translation update")
