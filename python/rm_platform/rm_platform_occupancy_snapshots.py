import jinja2
import os
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

LOG = Util.get_logger(__name__)
rmp_db = str(os.getenv("RMP_DB"))
dwh_db = str(os.getenv("DWH_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


RMP = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="rm_platform",
    schema="rm_platform",
)

count_dwh_date_util = RMP.execute("""select count(*) as count from dwh.utils.dates""")
dwh_date_util_count = count_dwh_date_util.fetchone()
count_prod_sync_inquiries = RMP.execute(
    """select count(*) as count from prod_repl.flatbook.inquiries"""
)
prod_sync_inquiries_count = count_prod_sync_inquiries.fetchone()
count_prod_sync_lease_inquiries = RMP.execute(
    """select count(*) as count from prod_repl.flatbook.lease_inquiries"""
)
prod_sync_lease_inquiries_count = count_prod_sync_lease_inquiries.fetchone()
count_prod_sync_internal_holds = RMP.execute(
    """select count(*) as count from prod_repl.flatbook.internal_holds"""
)
prod_sync_internal_holds_count = count_prod_sync_internal_holds.fetchone()
count_prod_sync_units = RMP.execute("""select count(*) as count from prod_repl.flatbook.units""")
prod_sync_units_count = count_prod_sync_units.fetchone()
count_prod_sync_cities = RMP.execute("""select count(*) as count from prod_repl.flatbook.cities""")
prod_sync_cities_count = count_prod_sync_cities.fetchone()
count_rmp_active_units = RMP.execute(
    """select count(*) as count from rm_platform.rm_platform.active_units"""
)
rmp_active_units_count = count_rmp_active_units.fetchone()
record_count_check = (
    dwh_date_util_count[0]
    * prod_sync_inquiries_count[0]
    * prod_sync_lease_inquiries_count[0]
    * prod_sync_internal_holds_count[0]
    * prod_sync_units_count[0]
    * prod_sync_cities_count[0]
    * rmp_active_units_count[0]
)
dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries"


if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    create_staging = os.path.join(
        os.path.dirname(__file__), "occupancy_snapshots_create_staging.sql"
    )
    sql_create_staging = jinja2.Template(_read_file(dir_path, create_staging)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    RMP.execute(sql_create_staging)
    LOG.info("staging table created...")

    insert_staging = os.path.join(
        os.path.dirname(__file__), "occupancy_snapshots_insert_staging.sql"
    )
    sql_insert_staging = jinja2.Template(_read_file(dir_path, insert_staging)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    RMP.execute(sql_insert_staging)
    LOG.info("staging table populated...")

    LOG.info(
        "deleting CURRENT_DATE records from " + str(rmp_db) + ".rm_platform.occupancy_snapshots ..."
    )
    truncate_rmp_prod = os.path.join(
        os.path.dirname(__file__), "occupancy_snapshots_truncate_rmp.sql"
    )
    sql_truncate_rmp_prod = jinja2.Template(_read_file(dir_path, truncate_rmp_prod)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    RMP.execute(sql_truncate_rmp_prod)

    LOG.info(
        "inserting records from staging table to "
        + str(rmp_db)
        + ".rm_platform.occupancy_snapshots ..."
    )
    load_rmp_prod = os.path.join(os.path.dirname(__file__), "occupancy_snapshots_load_rmp.sql")
    sql_load_rmp_prod = jinja2.Template(_read_file(dir_path, load_rmp_prod)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    RMP.execute(sql_load_rmp_prod)

    LOG.info("records updated " + str(rmp_db) + ".rm_platform.occupancy_snapshots ...")

    LOG.info("deleting staging table...")
    delete_staging = os.path.join(
        os.path.dirname(__file__), "occupancy_snapshots_delete_staging.sql"
    )
    sql_delete_staging = jinja2.Template(_read_file(dir_path, delete_staging)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    RMP.execute(sql_delete_staging)

LOG.info("completed " + str(rmp_db) + ".rm_platform.occupancy_snapshots update")
