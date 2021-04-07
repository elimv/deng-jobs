import click
import concurrent.futures
import json
import os
import traceback
from datetime import datetime, timezone
from dengbase.aws.aws_hook import AwsHook
from dengbase.postgres_hook import PostgresHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.flatbook.incsync import IncrementalSync
from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

LOG = Util.get_logger(__name__)

AWS_CREDS = AwsHook().get_credentials(region_name="us-east-1")
AWS_KEY_ID = AWS_CREDS[0]
AWS_SECRET_KEY = AWS_CREDS[1]
AWS_SESSION_TOKEN = AWS_CREDS[2]
BUCKET_NAME = "flatbookstaging-test"
FILE_KEY = "staging_data"
SELECT_ROLES = ["metabase_readonly", "prod_readonly", "readonly_genereal"]
All_PERM_ROLES = ["prod_writeread", "dwh_writeread", "sysadmin"]
FILE_FORMAT = """TYPE = CSV
                 FIELD_DELIMITER ="\x01'"
                 DATE_FORMAT=AUTO
                 TIME_FORMAT=AUTO
                 TIMESTAMP_FORMAT='YYYY-MM-DD HH24:MI:SS'
                 BINARY_FORMAT=UTF8
                 FIELD_OPTIONALLY_ENCLOSED_BY = '\042'
                 NULL_IF = ('\\N', 'NULL', 'NUL', '', '\116')
                 ESCAPE_UNENCLOSED_FIELD=NONE"""

SOURCE_DATABASE = os.getenv("SOURCE_DATABASE")
SOURCE_SCHEMA = os.getenv("SOURCE_SCHEMA")
TARGET_DATABASE = os.getenv("TARGET_DATABASE")
TARGET_SCHEMA = os.getenv("TARGET_SCHEMA")
DWH_DATABASE = os.getenv("DWH")

SNOWFLAKE = SonderSnowflake(
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse="data_etl",
    account=snowflake_default_config.account,
    role=snowflake_default_config.role,
    schema=snowflake_default_config.schema,
    database=snowflake_default_config.database,
)


def finish_up(start_time, sync_results):

    # sync complete, grant permissions
    grant_permissions()

    # Now done merging, insert data into prod_2_flatbook_sync
    end_time = datetime.utcnow()
    insert_sql = """
        insert into {DB}.{SCHEMA}.prod_2_netsuite_sync
        select '{job_start_time}'
            , '{job_end_time}'
            , '{SOURCE_DATABASE}.{SOURCE_SCHEMA}'
            , '{TARGET_DATABASE}.{TARGET_SCHEMA}'
            , 'complete'
            , parse_json('{MESSAGE}')""".format(
        DB=DWH_DATABASE,
        SCHEMA="DATA_JOB_MONITORING",
        job_start_time=start_time.strftime("%Y-%m-%d %H:%M:%S"),
        job_end_time=end_time.strftime("%Y-%m-%d %H:%M:%S"),
        SOURCE_DATABASE=SOURCE_DATABASE,
        SOURCE_SCHEMA=SOURCE_SCHEMA,
        TARGET_DATABASE=TARGET_DATABASE,
        TARGET_SCHEMA=TARGET_SCHEMA,
        MESSAGE=json.dumps(sync_results),
    )

    LOG.info("log sql: {}".format(insert_sql))
    SNOWFLAKE.execute(insert_sql)


def list_tables():
    return SNOWFLAKE.list_tables(database=SOURCE_DATABASE, schema=SOURCE_SCHEMA)


def grant_permissions():
    LOG.info("Granting Permissions")
    [
        SNOWFLAKE.execute(
            "grant select on all views in schema {TARGET_DATABASE}.{TARGET_SCHEMA} "
            "to role {ROLE};".format(
                TARGET_DATABASE=TARGET_DATABASE, TARGET_SCHEMA=TARGET_SCHEMA, ROLE=role
            )
        )
        for role in SELECT_ROLES
    ]
    [
        SNOWFLAKE.execute(
            "grant all on all views in schema {TARGET_DATABASE}.{TARGET_SCHEMA} "
            "to role {ROLE};".format(
                TARGET_DATABASE=TARGET_DATABASE, TARGET_SCHEMA=TARGET_SCHEMA, ROLE=role
            )
        )
        for role in All_PERM_ROLES
    ]
    [
        SNOWFLAKE.execute(
            "grant usage on schema {TARGET_DATABASE}.{TARGET_SCHEMA} to role {ROLE};".format(
                TARGET_DATABASE=TARGET_DATABASE, TARGET_SCHEMA=TARGET_SCHEMA, ROLE=role
            )
        )
        for role in SELECT_ROLES
    ]
    [
        SNOWFLAKE.execute(
            "grant all privileges on schema {TARGET_DATABASE}.{TARGET_SCHEMA} "
            "to role {ROLE};".format(
                TARGET_DATABASE=TARGET_DATABASE, TARGET_SCHEMA=TARGET_SCHEMA, ROLE=role
            )
        )
        for role in All_PERM_ROLES
    ]


def sync_table(sync, table):
    return sync.sync_table(table)


# run main function
@click.option(
    "--worker_threads", "-W", help="The number of sync worker threads running concurrently "
)
@click.option("--tables", "-T", help="A list of tables for which to create the views")
@click.command(help="Launch a new jupyter notebook container")
def main(tables=None, worker_threads="5"):

    try:

        table_list = list_tables() if tables is None else tables.split(",")
        table_list.remove("FIVETRAN_AUDIT") if "FIVETRAN_AUDIT" in table_list else table_list

        total = len(table_list)
        count = 0

        start_time = datetime.now(timezone.utc)
        LOG.info("Starting now at UTC: {}".format(start_time.strftime("%Y-%m-%d %H:%M:%S")))

        connections = [
            (
                SonderSnowflake(
                    user=os.getenv("SNOWFLAKE_USER"),
                    password=os.getenv("SNOWFLAKE_PASSWORD"),
                    warehouse="data_etl",
                    account=snowflake_default_config.account,
                    role=snowflake_default_config.role,
                    schema=snowflake_default_config.schema,
                    database=snowflake_default_config.database,
                ),
                PostgresHook(
                    host="flatbook-master.db.eng.sonder.com",
                    schema="***REMOVED***",
                    port=5432,
                    login="read_only_user",
                    password="***REMOVED***",
                ),
            )
            for x in range(0, int(worker_threads))
        ]

        sync_worker = [
            IncrementalSync(
                SOURCE_DATABASE,
                SOURCE_SCHEMA,
                TARGET_DATABASE,
                TARGET_SCHEMA,
                DWH_DATABASE,
                Util.get_logger("{}_worker_{}".format(__name__, str(ind))),
                x[0],
                x[1],
                ind,
            )
            for ind, x in enumerate(connections)
        ]

        sync_results = {}

        LOG.info("Total table count = {}".format(total))

        with concurrent.futures.ThreadPoolExecutor(max_workers=int(worker_threads)) as executor:

            sync_load = {
                ind: executor.submit(sync_table, v, table_list.pop())
                for ind, v in enumerate(sync_worker)
            }

            while count < total:

                future_list = concurrent.futures.as_completed(sync_load.values())

                for future in future_list:
                    res, table, id, worker = future.result()
                    count += 1
                    if len(table_list) > 0:
                        sync_load.update(
                            {id: executor.submit(sync_table, worker, table_list.pop())}
                        )
                    LOG.info("Sync worker id [{}] for table [{}] finished.".format(id, table))
                    sync_results[table] = res

        finish_up(start_time, sync_results)

    except Exception as e:
        end_time = datetime.utcnow()
        LOG.exception(e)

        insert_sql = """
        insert into {DB}.{SCHEMA}.prod_2_netsuite_sync
        select '{job_start_time}'
            , '{job_end_time}'
            , '{SOURCE_SCHEMA}'
            , '{TARGET_SCHEMA}'
            , 'failed'
            , parse_json($${MESSAGE}$$)""".format(
            DB=DWH_DATABASE,
            SCHEMA="DATA_JOB_MONITORING",
            job_start_time=start_time.strftime("%Y-%m-%d %H:%M:%S"),
            job_end_time=end_time.strftime("%Y-%m-%d %H:%M:%S"),
            SOURCE_SCHEMA=SOURCE_SCHEMA,
            TARGET_SCHEMA=TARGET_SCHEMA,
            MESSAGE=json.dumps({"error": traceback.format_exc()}),
        )

        LOG.info("log sql: {}".format(insert_sql))
        SNOWFLAKE.execute(insert_sql)

        SNOWFLAKE.close()
        [(conn[0].close(), conn[1].dispose()) for conn in connections]
        raise
    finally:
        SNOWFLAKE.close()
        [(conn[0].close(), conn[1].dispose()) for conn in connections]


if __name__ == "__main__":
    main()
