# log -- count records in onyx.pm_
# update tracking table with hotels to pick
# log -- update stats
# pick records based on updated tracking table
# snapshot these picked records
# log -- picked records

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
dbt_schema = "ONYX"
audit_schema = "ONYX_AUDIT"
GRANT_SQL_RO_GENERAL = "GRANT SELECT ON ALL TABLES IN SCHEMA {}.{} TO ROLE READONLY_GENERAL"
query_parameters = snapshot_dt


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


def _grant_role_on_schema(db_name, schema_name):
    LOG.info("Grant roles... ")
    DWH.execute(GRANT_SQL_RO_GENERAL.format(db_name, schema_name))
    LOG.info("READ_ONLY granted on... " + db_name + "." + schema_name)


table_list = [
    {"primary_table": "pm_property_maintenance"},
    {"primary_table": "pr_payment_record"},
]


def main():
    LOG.info(
        "Starting... "
        + "env : "
        + str(prod_repl_db)
        + " | "
        + str(dwh_db)
        + " | "
        + str(execution_timestamp)
        + " | "
        + str(query_parameters)
    )
    for entry in table_list:
        primary_table = entry["primary_table"].upper()
        primary_tbl = dbt_schema + "." + primary_table
        tracker_table = "TRACKER_" + primary_table
        tracker_tbl = dwh_db + "." + audit_schema + "." + tracker_table
        sql_file = entry["primary_table"].lower() + "_tracker.sql"
        sql_file_path = "queries/" + sql_file
        query_template = _read_file(sql_file_path)
        sql_to_execute = jinja2.Template(query_template).render(
            dwh_db=dwh_db, prod_repl_db=prod_repl_db, snapshot_date=query_parameters
        )
        LOG.info("Starting updates for tracker... " + tracker_tbl + " using table: " + primary_tbl)
        LOG.info("Executing UPSERT query... ")
        # LOG.info(query_parameters)
        # LOG.info(sql_to_execute)
        # LOG.info(" %s", sql_to_execute)
        DWH.execute(sql_to_execute)
        LOG.info("Updated ... " + tracker_tbl)
    _grant_role_on_schema(db_name=dwh_db, schema_name=audit_schema)
    LOG.info("Done ;-)")


if __name__ == "__main__":
    main()
    LOG.info("All Done ;-)")
