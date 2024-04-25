from dataclasses import dataclass

import asyncio
import boto3
import click
import json
import os
import pytz
import time
from datetime import date, datetime, timezone
from dengbase.datadog_hook import DatadogHook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from typing import Dict, List

from python.jasoos.async_s3.async_key_downloader import async_download_keys_to_queue
from python.jasoos.async_s3.async_key_lister import async_list_keys_in_prefixes_to_queue
from python.jasoos.async_s3.async_prefix_lister import async_list_prefixes_in_prefixes
from python.jasoos.async_snowflake.async_snowflake_loader import async_load_to_snowflake_from_queue
from python.jasoos.utils.s3_filter import JasoosS3Filter

# The files that need to be ingested have the following S3 key prefix hierarchy:
# bucket:[reporter]/[topic]-[version]/[date]/[files_to_be_ingested]

QUEUE_SIZE = 3000


@click.command()
@click.option("--bucket", required=True, help="S3 bucket name")
@click.option(
    "--ignore-data-before-date",
    required=False,
    default="2023-10-14",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help=(
        "Used to ignore date prefixes lower than this value in the S3 bucket "
        "if there are no records already loaded into Snowflake for the reporter/topic. "
        "Useful to avoid large S3 scans in testing/development/staging."
    ),
)
@click.option(
    "--data-interval-end",
    required=False,
    default=datetime.now(timezone.utc),
    type=click.DateTime(formats=["%Y-%m-%d %H:%M:%S%z"]),
    help=(
        "Gets passed down as an Airflow variable {{ data_interval_end }}. "
        "Represents the maximum timestamp the data can have "
        "to ensure that we are ignoring data that is arriving while the job is paginating "
        "S3 prefix contents as this causes issues. "
        "In the format YYYY-MM-DD HH:MM:SSz"
    ),
)
def main(bucket: str, ignore_data_before_date: date, data_interval_end: datetime) -> None:
    logger.info(f"Starting S3 event log ingestion to Snowflake...\nlocal variables: {locals()}")
    asyncio.run(async_main(bucket, ignore_data_before_date, data_interval_end))


async def async_main(
    bucket: str, ignore_data_before_date: date, data_interval_end: datetime
) -> None:
    start_time = time.monotonic()
    latest_reporter_topic_datetimes = _get_latest_reporter_topic_snowflake_datetime()
    s3_filter = JasoosS3Filter(
        snowflake_latest_datetimes=latest_reporter_topic_datetimes,
        data_interval_end=data_interval_end,
        ignore_data_before_date=ignore_data_before_date,
    )

    s3_prefixes_to_list = await _generate_s3_prefixes_to_list(
        s3_bucket_name=bucket, s3_filter=s3_filter
    )
    _create_staging_table()
    download_queue = asyncio.Queue(maxsize=QUEUE_SIZE)
    snowflake_queue = asyncio.Queue(maxsize=QUEUE_SIZE)

    list_s3_keys_task = asyncio.create_task(
        async_list_keys_in_prefixes_to_queue(
            s3_bucket=bucket,
            s3_key_prefixes=s3_prefixes_to_list,
            download_queue=download_queue,
            s3_filter=s3_filter,
        )
    )

    download_s3_keys_task = asyncio.create_task(
        async_download_keys_to_queue(
            s3_bucket=bucket, download_queue=download_queue, snowflake_queue=snowflake_queue
        )
    )

    snowflake_loading_task = asyncio.create_task(
        async_load_to_snowflake_from_queue(
            snowflake_queue=snowflake_queue, sonder_snowflake=_get_sonder_snowflake()
        )
    )
    tasks = [list_s3_keys_task, download_s3_keys_task, snowflake_loading_task]
    task_results = await asyncio.gather(*tasks)
    num_of_files_loaded_to_staging = task_results[2]

    _insert_new_records_from_staging_table()

    end_time = time.monotonic()
    elapsed_time = end_time - start_time
    _send_datadog_metrics(
        time_to_load=elapsed_time, number_of_files_loaded=num_of_files_loaded_to_staging
    )


async def _generate_s3_prefixes_to_list(
    s3_bucket_name: str, s3_filter: JasoosS3Filter
) -> List[str]:
    """Generates a list of prefixes that contain the events that need to be listed"""
    logger.info("Generating S3 prefixes to list...")
    reporters_topics_dates_s3 = await _get_reporters_topics_dates_s3(s3_bucket_name=s3_bucket_name)
    date_pruned_prefixes_to_list = _generate_date_pruned_s3_prefixes_to_list(
        reporters_topics_dates_s3=reporters_topics_dates_s3, s3_filter=s3_filter
    )
    return date_pruned_prefixes_to_list


async def _get_reporters_topics_dates_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    """Get all the date prefixes for each of the reporter/topic prefixes"""
    reporters_topics = await _get_reporters_topics_s3(s3_bucket_name=s3_bucket_name)
    reporters_topics_prefixes = [
        f"{reporter}/{topic}" for reporter, topics in reporters_topics.items() for topic in topics
    ]
    logger.info(
        f"Getting reporters/topics/dates prefixes from S3 for {len(reporters_topics_prefixes)} "
        "reporters/topics..."
    )
    reporters_topics_dates = await async_list_prefixes_in_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters_topics_prefixes
    )
    return reporters_topics_dates


async def _get_reporters_topics_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    """Get all the topic prefixes for each of the reporter prefixes in the bucket"""
    reporters = _get_reporters_s3(s3_bucket_name=s3_bucket_name)
    logger.info(f"Getting reporters/topics prefixes from S3 for {len(reporters)} reporters...")
    reporter_topics = await async_list_prefixes_in_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters
    )
    return reporter_topics


def _get_reporters_s3(s3_bucket_name: str) -> List:
    """Get all the reporter prefixes in the bucket"""
    s3_client = _get_s3_client()
    logger.info("Getting reporter prefixes from S3...")
    result = s3_client.list_objects_v2(Bucket=s3_bucket_name, Delimiter="/")
    reporter_prefixes = [
        reporter["Prefix"].rstrip("/") for reporter in result.get("CommonPrefixes", [])
    ]
    return reporter_prefixes


def _generate_date_pruned_s3_prefixes_to_list(
    reporters_topics_dates_s3: List[Dict[str, List]],
    s3_filter: JasoosS3Filter,
):
    """
    This removes all but the most recently loaded date prefixes onwards.
    We go back one hour out of precaution since the process that places
    the files in the prefixes likely generates the prefix slightly before
    making the call to place the object into S3. This ensures we get files that might
    have been placed in the previous date due to this potential latency around midnight.
    """
    logger.info("Pruning date prefixes...")
    prefixes_to_list = []
    for reporter_topic in reporters_topics_dates_s3.keys():
        reporter_prefixes_to_list = [
            f"{reporter_topic}/{date}"
            for date in reporters_topics_dates_s3[reporter_topic]
            if s3_filter.is_date_prefix_new(reporter_topic, date)
        ]
        prefixes_to_list.extend(reporter_prefixes_to_list)
    logger.info(
        "Discarded older date prefixes "
        f"{len([date for dates in reporters_topics_dates_s3.values() for date in dates])} -> "
        f"{len(prefixes_to_list)}"
    )
    return prefixes_to_list


def _get_latest_reporter_topic_snowflake_datetime() -> Dict[str, datetime]:
    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    logger.info(
        "Getting the most recent S3 timestamps of previous ingested topic events from Snowflake..."
    )
    sql = (
        "SELECT reporter, topic, version, MAX(last_modified_s3_datetime_utc) AS max_date "
        "FROM IDENTIFIER(%s) "
        "WHERE last_modified_s3_datetime_utc IS NOT NULL "
        "GROUP BY reporter, topic, version"
    )
    snowflake_response = sonder_snowflake.ret_query(sql=sql, params=(connection_params.table,))
    reporter_topic_latest_datetime = {}
    for row in snowflake_response:
        reporter_topic = f"{row['REPORTER']}/{row['TOPIC']}-{row['VERSION']}"
        reporter_topic_latest_datetime[reporter_topic] = pytz.utc.localize(row["MAX_DATE"])
    logger.info(f"Latest reporter/topics S3 datetimes: {reporter_topic_latest_datetime}")
    return reporter_topic_latest_datetime


def _create_staging_table() -> None:
    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    create_staging_table_sql = (
        "CREATE OR REPLACE TABLE IDENTIFIER(%s) LIKE IDENTIFIER(%s) COPY GRANTS"
    )
    sonder_snowflake.execute(
        create_staging_table_sql,
        sql_params=(connection_params.staging_table, connection_params.table),
    )


def _insert_new_records_from_staging_table() -> None:
    """Boto3 S3's methods return the LastModified datetime only accurate down to the second.
    Since we get ~ 17 events per second, there is an issue with duplication. This method
    creates a staging table and inserts only new records to the live table.
    """
    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    parse_json_sql = (
        "UPDATE IDENTIFIER(%s) SET " "tags = parse_json(tags), payload = parse_json(payload)"
    )
    sonder_snowflake.execute(
        parse_json_sql,
        sql_params=[
            connection_params.staging_table,
        ],
    )

    insert_new_records_sql = (
        "INSERT INTO IDENTIFIER(%s) "
        "SELECT source.* FROM IDENTIFIER(%s) AS source "
        "LEFT JOIN IDENTIFIER(%s) AS target "
        "ON source.message_id = target.message_id "
        "WHERE target.message_id IS NULL "
        "ORDER BY source.reporter, source.topic, "
        "source.version, source.last_modified_s3_datetime_utc"
    )
    sonder_snowflake.execute(
        insert_new_records_sql,
        sql_params=[
            connection_params.table,
            connection_params.staging_table,
            connection_params.table,
        ],
    )


def _get_sonder_snowflake():
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = SonderSnowflake(
        user=connection_params.user,
        password=connection_params.password,
        warehouse=connection_params.warehouse,
        account=connection_params.account,
        role=connection_params.role,
        database=connection_params.database,
        schema=connection_params.schema,
    )
    return sonder_snowflake


@lru_cache()
def _get_dwh_connection_params():
    @dataclass
    class JasoosConnectionParameters:
        user: str
        password: str
        warehouse: str
        account: str
        role: str
        database: str
        schema: str
        table: str
        staging_table: str

    return JasoosConnectionParameters(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        table=os.environ["SNOWFLAKE_TABLE"],
        staging_table=f"{os.environ['SNOWFLAKE_TABLE']}_STAGING",
    )


@lru_cache()
def _get_s3_client():
    s3_client = boto3.client("s3")
    return s3_client


def _send_datadog_metrics(time_to_load: int, number_of_files_loaded: int) -> None:
    if not os.getenv("ALLY__TASK_IDENTIFIER"):
        logger.warning(
            "The absence of the environment variable 'ALLY__TASK_IDENTIFIER' implies that this "
            "process is not running in Airflow. Skipping sending metrics to Datadog."
        )
        return
    task_identifier = json.loads(os.getenv("ALLY__TASK_IDENTIFIER"))
    job = task_identifier["dag"]
    task = task_identifier["task"]
    environment = task_identifier["environment"]
    datadog_hook = DatadogHook(
        api_key=os.getenv("DATA_ENG_DATADOG_API_KEY"),
        app_key=os.getenv("DATA_ENG_DATADOG_APP_KEY"),
    )
    try:
        datadog_hook.send_metric(
            metric_name=f"airflow.jobs.{job}.{task}.seconds_to_load_to_snowflake",
            datapoint=time_to_load,
            tags=[f"environment:{environment}"],
            type_="count",
        )
        datadog_hook.send_metric(
            metric_name=f"airflow.jobs.{job}.{task}.files_loaded",
            datapoint=number_of_files_loaded,
            tags=[f"environment:{environment}"],
            type_="count",
        )
    except Exception as e:
        logger.error(f"Failed to send metrics to Datadog: {e}")


if __name__ == "__main__":
    main()
