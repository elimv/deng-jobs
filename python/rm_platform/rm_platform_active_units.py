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

count_prod_sync_units = RMP.execute('''select count(*) as count from prod_repl.flatbook.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()
count_flatbook_derived_units = RMP.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()
record_count_check = prod_sync_units_count[0] * flatbook_derived_units_count[0]
dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries"


if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_prod = os.path.join(os.path.dirname(__file__), 'active_units_create_staging.sql')
    sql_create_prod = jinja2.Template(_read_file(dir_path, create_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_create_prod)
    LOG.info("staging table created...")

    insert_prod = os.path.join(os.path.dirname(__file__), 'active_units_insert_staging.sql')
    sql_insert_prod = jinja2.Template(_read_file(dir_path, insert_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_insert_prod)
    LOG.info("staging table populated...")

    LOG.info("deleting records from " + str(rmp_db) + ".rm_platform.active_units ...")
    truncate_rmp_prod = os.path.join(os.path.dirname(__file__), 'active_units_truncate_rmp.sql')
    sql_truncate_rmp_prod = jinja2.Template(_read_file(dir_path, truncate_rmp_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_truncate_rmp_prod)

    LOG.info("inserting records from staging table to " + str(rmp_db) + ".rm_platform.active_units ...")
    load_prod = os.path.join(os.path.dirname(__file__), 'active_units_load_rmp.sql')
    sql_load_prod = jinja2.Template(_read_file(dir_path, load_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_load_prod)

    LOG.info("records updated " + str(rmp_db) + ".rm_platform.active_units ...")

    LOG.info("deleting staging table...")
    delete_prod = os.path.join(os.path.dirname(__file__), 'active_units_delete_staging.sql')
    sql_delete_prod = jinja2.Template(_read_file(dir_path, delete_prod)).render(dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db)
    RMP.execute(sql_delete_prod)

LOG.info("completed " + str(rmp_db) + ".rm_platform.active_units update")
