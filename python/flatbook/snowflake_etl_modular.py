import click
import concurrent.futures
import json
import os
import traceback
import uuid
from contextlib import suppress
from datetime import datetime
from dengbase.postgres_hook import PostgresHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from functools import wraps
from typing import Any, Dict, List

from python.flatbook.incsync import IncrementalSync
from python.snowflake_default_config import get_snowflake_default_config
from python.utils.hook_adapter import get_postgres_hook_from_secret

snowflake_default_config = get_snowflake_default_config()

logger = Util.get_logger(__name__)

ROLE_GRANTS = {"readonly_general": "SELECT", "metabase_readonly": "SELECT", "data": "ALL"}
SOURCE_DATABASE = os.environ["SOURCE_DATABASE"]
SOURCE_SCHEMA = os.environ["SOURCE_SCHEMA"]
TARGET_DATABASE = os.environ["DEST_DATABASE"]
TARGET_SCHEMA = os.environ["DEST_SCHEMA"]
DWH_DATABASE = os.environ["DWH"]

PROD_RDS_FLATBOOK_SECRET_NAME = "prod/postgres/flatbookro"


def with_sonder_snowflake(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        sonder_snowflake = _get_sonder_snowflake_connection()

        try:
            result = func(*args, **kwargs, sonder_snowflake=sonder_snowflake)
        finally:
            sonder_snowflake.close()
        return result

    return wrapped


def _get_sonder_snowflake_connection():
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="data_etl",
        account=snowflake_default_config.account,
        role=snowflake_default_config.role,
        schema=snowflake_default_config.schema,
        database=snowflake_default_config.database,
    )
    return sonder_snowflake


def _get_postgres_connection():
    return get_postgres_hook_from_secret(secret_name=PROD_RDS_FLATBOOK_SECRET_NAME)


def split_comma_separated_tables(context, param, value) -> List[str]:
    if value is not None:
        tables = value.split(",")
    else:
        tables = list_tables()
    return tables


@click.option(
    "--tables",
    "-T",
    help="A list of tables for which to create the views",
    default=None,
    callback=split_comma_separated_tables,
)
@click.option(
    "--worker_threads",
    "-W",
    "number_of_worker_threads",
    help="The number of sync worker threads running concurrently",
    type=int,
    default=5,
)
@click.command(help="Sync flatbook tables from Postgres RDS to Snowflake")
def main(tables: List[str], number_of_worker_threads: int):

    logger.info("==============================================================")
    logger.info("Current build: {}".format(os.getenv("GIT_SHA", "unset")))
    logger.info("==============================================================")

    with suppress(ValueError):
        tables.remove("FIVETRAN_AUDIT")

    start_time = datetime.utcnow()
    logger.info(f"Starting now at UTC: {start_time.isoformat()}")
    logger.info(f"Total table count = {len(tables)}")

    try:
        sync_results = _sync_tables_concurrently(tables, number_of_worker_threads)
        finish_up(start_time, sync_results)
    except Exception as e:
        end_time = datetime.utcnow()
        logger.exception(e)
        _store_error_in_database(end_time, start_time)
        raise


@with_sonder_snowflake
def list_tables(sonder_snowflake: SonderSnowflake) -> List[str]:
    return sonder_snowflake.list_tables(database=SOURCE_DATABASE, schema=SOURCE_SCHEMA)


def _sync_tables_concurrently(
    tables: List[str], number_of_threads: int
) -> Dict[str, Dict[str, Any]]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=number_of_threads) as executor:
        futures = [executor.submit(sync_table, table) for table in tables]

        sync_results = {}
        for future in concurrent.futures.as_completed(futures):
            result, table, sync_worker_id, _ = future.result()
            logger.info(f"Sync worker id [{sync_worker_id}] for table [{table}] finished.")
            sync_results[table] = result
    return sync_results


def sync_table(table: str):
    snowflake_connection = _get_sonder_snowflake_connection()
    postgres_connection = _get_postgres_connection()
    sync_worker = _create_sync_worker(snowflake_connection, postgres_connection)

    try:
        result = sync_worker.sync_table(table)
    finally:
        sync_worker.cleanup()

    return result


def _create_sync_worker(
    snowflake_connection: SonderSnowflake, postgres_connection: PostgresHook
) -> IncrementalSync:
    identifier = uuid.uuid4()

    sync_worker = IncrementalSync(
        SOURCE_DATABASE,
        SOURCE_SCHEMA,
        TARGET_DATABASE,
        TARGET_SCHEMA,
        DWH_DATABASE,
        Util.get_logger(f"{__name__}_worker_{identifier}"),
        snowflake_connection,
        postgres_connection,
        identifier,
    )

    return sync_worker


@with_sonder_snowflake
def finish_up(start_time, sync_results, sonder_snowflake: SonderSnowflake) -> None:

    # sync complete, grant permissions
    grant_permissions()

    # insert data into prod_2_flatbook_sync
    end_time = datetime.utcnow()
    insert_sql = """
        insert into {DB}.{SCHEMA}.prod_2_flatbook_sync
        select '{job_start_time}'
            , '{job_end_time}'
            , '{SOURCE_DATABASE}.{SOURCE_SCHEMA}'
            , '{TARGET_DATABASE}.{TARGET_SCHEMA}'
            , 'complete'
            , parse_json('{MESSAGE}')
        """.format(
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

    logger.info("log sql: {}".format(insert_sql))
    sonder_snowflake.execute(insert_sql)


@with_sonder_snowflake
def grant_permissions(sonder_snowflake: SonderSnowflake) -> None:
    logger.info("Granting Permissions")
    for role, grant in ROLE_GRANTS.items():
        sonder_snowflake.execute(
            f"GRANT {grant} ON ALL VIEWS IN SCHEMA {TARGET_DATABASE}.{TARGET_SCHEMA} TO ROLE {role}"
        )


@with_sonder_snowflake
def _store_error_in_database(end_time, start_time, sonder_snowflake: SonderSnowflake) -> None:
    insert_sql = """
        insert into {DB}.{SCHEMA}.prod_2_flatbook_sync
        select '{job_start_time}'
            , '{job_end_time}'
            , '{SOURCE_SCHEMA}'
            , '{TARGET_SCHEMA}'
            , 'failed'
            , parse_json($${MESSAGE}$$)
        """.format(
        DB=DWH_DATABASE,
        SCHEMA="DATA_JOB_MONITORING",
        job_start_time=start_time.strftime("%Y-%m-%d %H:%M:%S"),
        job_end_time=end_time.strftime("%Y-%m-%d %H:%M:%S"),
        SOURCE_SCHEMA=SOURCE_SCHEMA,
        TARGET_SCHEMA=TARGET_SCHEMA,
        MESSAGE=json.dumps({"error": traceback.format_exc()}),
    )

    logger.info("log sql: {}".format(insert_sql))
    sonder_snowflake.execute(insert_sql)


if __name__ == "__main__":
    main()
