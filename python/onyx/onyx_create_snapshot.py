import jinja2
import os
import sys
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path

dwh_db = str(os.getenv("DWH_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))
S3_BUCKET = str(os.getenv("S3_BUCKET"))
snapshot_dt = sys.argv[1]


LOG = Util.get_logger(__name__)
aws_creds = AwsHook().get_credentials(region_name="us-east-1")
execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="prod_repl",
    schema="core_data_models",
)
CREATE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS {}
        AS SELECT * , to_date('{}','YYYY-MM-DD') as SNAPSHOT_DATE
        FROM {} WHERE 1=0"""
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} (SELECT * FROM {})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT *, to_date('{}','YYYY-MM-DD') as SNAPSHOT_DATE FROM ({}) "
INSERT_INTO_SQL = (
    "INSERT INTO {} VALUES (CURRENT_DATE, CURRENT_TIMESTAMP::TIMESTAMP_NTZ, '{}', {)::number,'{}')"
)
DELETE_CURRENT_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = to_date('{}','YYYY-MM-DD')"
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM ({})"
GRANT_SQL_RO_GENERAL = "GRANT SELECT ON ALL TABLES IN SCHEMA {}.{} TO ROLE READONLY_GENERAL"

dbt_schema = "ONYX"
audit_schema = "ONYX_AUDIT"
snapshot_schema = "ONYX_SNAPSHOTS"
dt = datetime.strptime(snapshot_dt, "%Y-%m-%d")
query_parameters = dt.date()


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


def _grant_role_on_schema(db_name, schema_name):
    LOG.info("Grant roles... ")
    DWH.execute(GRANT_SQL_RO_GENERAL.format(db_name, schema_name))
    LOG.info("READ_ONLY granted on... " + db_name + "." + schema_name)


def _onyx_event_log(impact_object, impact_numeric, detail):
    log_table_name = "EVENT_LOG"
    log_table = dwh_db + "." + audit_schema + "." + log_table_name
    insert_query_event_log = INSERT_INTO_SQL.format(
        log_table, impact_object, impact_numeric, detail
    )
    DWH.execute(insert_query_event_log)
    LOG.info("Logged details to... " + log_table + " " + str(execution_timestamp))


def _table_update_operations(table):
    primary_table_name = table
    snapshot_table_name = primary_table_name + "_SNAPSHOTS"
    staging_schema_name = snapshot_schema + "_STAGING"
    primary_table = prod_repl_db + "." + dbt_schema + "." + primary_table_name
    staging_table = prod_repl_db + "." + staging_schema_name + "." + snapshot_table_name
    final_table = prod_repl_db + "." + snapshot_schema + "." + snapshot_table_name
    snapshot_date = query_parameters
    LOG.info("Working on " + final_table)
    LOG.info(snapshot_date)

    query_dir_path = "queries/" + snapshot_table_name.lower() + ".sql"
    query_template = _read_file(query_dir_path)
    sql_to_execute = jinja2.Template(query_template).render(
        dwh_db=dwh_db, snapshot_date=query_parameters
    )

    DWH.execute(CREATE_TABLE_SQL.format(staging_table, snapshot_date, primary_table))
    DWH.execute(CREATE_TABLE_SQL.format(final_table, snapshot_date, primary_table))
    LOG.info(snapshot_date)
    truncate_table_sql = TRUNCATE_TABLE_SQL.format(staging_table)
    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")

    insert_query_to_staging_sql = INSERT_TABLE_SQL.format(
        staging_table, snapshot_date, sql_to_execute
    )
    LOG.info("Executing... %s", insert_query_to_staging_sql)
    DWH.execute(insert_query_to_staging_sql)
    LOG.info(
        "Inserted records... into staging table... "
        + staging_table
        + " from query: "
        + sql_to_execute
    )

    delete_current_date_sql = DELETE_CURRENT_SQL.format(final_table, snapshot_date)
    LOG.info(
        "Deleting... CURRENT_DATE snapshot from " + final_table + "... %s", delete_current_date_sql
    )
    DWH.execute(delete_current_date_sql)
    LOG.info("Deleted CURRENT_DATE snapshot from " + final_table)

    insert_table_staging_to_final_sql = INSERT_QUERY_SQL.format(final_table, staging_table)
    LOG.info("Executing... %s", insert_table_staging_to_final_sql)
    DWH.execute(insert_table_staging_to_final_sql)
    LOG.info("Final table " + final_table + " updated... " + str(execution_timestamp))

    # rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    # activity_type = "TABLE_INSERT"
    # log_table = "LOG_EVENTS"
    # DWH.execute(INSERT_INTO_SQL.format(dwh_db, audit_schema, log_table)
    # )
    # LOG.info(
    #    "Table updates noted...  " + str(dwh_db) + "." + str(audit_schema) + "." + str(log_table)
    # )

    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")
    _grant_role_on_schema(db_name=prod_repl_db, schema_name=snapshot_schema)


table_list = [{"table": "PM_PROPERTY_MAINTENANCE"}, {"table": "PR_PAYMENT_RECORD"}]


def main():
    LOG.info(
        "Starting Onyx SNAPSHOTS... "
        + "env : "
        + str(prod_repl_db)
        + " | "
        + str(dwh_db)
        + " | "
        + str(execution_timestamp)
        + " | "
        + str(query_parameters)
    )
    for table in table_list:
        table_nm = table["table"]
        _table_update_operations(table=table_nm)
    LOG.info("Done ;-)")


if __name__ == "__main__":
    main()
    LOG.info("All Done ;-)")
