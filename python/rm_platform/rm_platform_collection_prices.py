import jinja2
import os
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path

LOG = Util.get_logger(__name__)
rmp_db = str(os.getenv("RMP_DB"))
dwh_db = str(os.getenv("DWH_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))
staging_database = "rm_platform_staging"


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


RMP = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database=rmp_db,
    schema="rm_platform",
)

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} LIKE {} "
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} ({})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {} "
DELETE_RECORDS_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = CURRENT_DATE"


table = [
    {
        "staging_db": staging_database,
        "staging_schema": "rmp_staging",
        "sql_query": "queries/collection_prices.sql",
        "target_db": rmp_db,
        "target_schema": "rm_platform",
        "table": "collection_prices",
    }
]

for entry in table:
    staging_db = entry["staging_db"]
    staging_schema = entry["staging_schema"]
    staging_table = staging_db + "." + staging_schema + "." + entry["table"]
    target_db = entry["target_db"]
    target_schema = entry["target_schema"]
    target_table = target_db + "." + target_schema + "." + entry["table"]
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_path = entry["sql_query"]
    sql_query = jinja2.Template(_read_file(query_path)).render(
        dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
    )
    _create_table_sql = CREATE_TABLE_SQL.format(staging_table, target_table)
    LOG.info("Creating staging table as:  %s", _create_table_sql)
    RMP.execute(_create_table_sql)
    _insert_query_sql = INSERT_QUERY_SQL.format(staging_table, sql_query)
    LOG.info("Insert to staging table as:  %s", _insert_query_sql)
    RMP.execute(_insert_query_sql)
    _delete_records_sql = DELETE_RECORDS_SQL.format(target_table)
    LOG.info("Delete current_date records as:  %s", _delete_records_sql)
    RMP.execute(_delete_records_sql)
    _insert_table_sql = INSERT_TABLE_SQL.format(target_table, staging_table)
    LOG.info("Insert records from staging to final as:  %s", _insert_table_sql)
    RMP.execute(_insert_table_sql)
    _truncate_table_sql = TRUNCATE_TABLE_SQL.format(staging_table)
    LOG.info("Truncate staging table as:  %s", _truncate_table_sql)
    RMP.execute(_truncate_table_sql)
LOG.info("All Done")
