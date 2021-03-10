import os
from dengbase.postgres_hook import PostgresHook
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path

LOG = Util.get_logger(__name__)
RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_HOST = str(os.getenv("RMP_RDS_DB_HOST"))
RMP_RDS_DB = str(os.getenv("RMP_RDS_DB_NAME"))
RMP_RDS_PORT = "5432"
RMP_STAGING_SCHEMA = "staging"
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"

RMP_RDS = PostgresHook(
    login=RMP_RDS_USER,
    password=RMP_RDS_PASSWORD,
    host=RMP_RDS_HOST,
    port=RMP_RDS_PORT,
    schema=RMP_RDS_DB,
)


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


def _postgres_table_update_and_index(table_nm):
    tbl_nm = table_nm.split(".")[-1]
    table_update_stmnt = "rds_sql/rmp_uoc_latest_update.sql"
    table_index_stmnt = "rds_sql/rmp_uoc_latest_index.sql"
    update_stmnt = _read_file(table_update_stmnt)
    LOG.info("Starting update table... " + tbl_nm)
    RMP_RDS.execute(update_stmnt)
    # LOG.info(update_stmnt) #query-script
    LOG.info("Updates DONE... " + tbl_nm)
    RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(table_nm))
    LOG.info("Vacuumed... " + table_nm)
    index_stmnt = _read_file(table_index_stmnt)
    LOG.info("Indexing table... " + tbl_nm)
    RMP_RDS.execute(index_stmnt)
    LOG.info("Indexing DONE... " + tbl_nm)


def main():
    tbl = str("rm_platform.uoc_latest")
    _postgres_table_update_and_index(table_nm=tbl)


if __name__ == "__main__":
    main()
    LOG.info("All Done")
