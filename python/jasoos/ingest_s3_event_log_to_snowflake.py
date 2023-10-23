import asyncio
import boto3
import click
import os
import pytz
from datetime import datetime, timedelta, timezone
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from typing import Dict, List

from python.jasoos.async_s3.async_key_downloader import async_download_keys_to_queue
from python.jasoos.async_s3.async_key_lister import async_list_keys_in_prefixes_to_queue
from python.jasoos.async_s3.async_prefix_lister import async_list_prefixes_in_prefixes
from python.jasoos.async_snowflake.async_snowflake_loader import async_load_to_snowflake_from_queue
from python.jasoos.utils.s3_filter import JasoosS3Filter

# The files that need to be ingested have the following S3 key path hierarchy:
# bucket:[reporter]/[topic]/[date]/[files_to_be_ingested]


def localize_snowpipe_cutoff_to_utc(ctx, param, value):
    if value and not value.tzinfo:
        return pytz.utc.localize(value)
    else:
        return value


@click.command()
@click.option("--bucket", required=True, help="S3 bucket name")
@click.option(
    "--snowpipe-cutoff-datetime",
    required=False,
    default=datetime.now(timezone.utc) - timedelta(hours=2),
    callback=localize_snowpipe_cutoff_to_utc,
    type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S"]),
    help=(
        "The date to be used when running the job for the first time after the Snowpipe "
        "ingestion is turned off. This is to account for the lack of S3 timestamps in "
        "the data that has been already loaded"
        "YYYY-MM-DDTHH:MM:SS"
    ),
)
@click.option(
    "--data-interval-end",
    required=False,
    default=datetime.now(timezone.utc),
    type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S%z"]),
    help=(
        "Gets passed down as an Airflow variable {{ data_interval_end }}. "
        "Represents the maximum timestamp the data can have "
        "to ensure that we are ignoring data that is arriving while the job is paginating "
        "S3 prefix contents as this causes issues. "
        "In the format YYYY-MM-DDTHH:MM:SS"
    ),
)
@click.option(
    "--testing",
    is_flag=True,
    help=(
        "A flag used for testing which caps the number of prefixes "
        "to list files for for quick run times and debugging"
    ),
)
def main(
    bucket: str, snowpipe_cutoff_datetime: datetime, data_interval_end: datetime, testing: bool
) -> None:
    asyncio.run(async_main(bucket, snowpipe_cutoff_datetime, data_interval_end, testing))


async def async_main(
    bucket: str, snowpipe_cutoff_datetime: datetime, data_interval_end: datetime, testing: bool
) -> None:
    if testing:
        assert os.getenv("ALLY_ENVIRONMENT") in ("development", "local")

    s3_prefixes_to_list = await _generate_s3_prefixes_to_list(
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime, s3_bucket_name=bucket, testing=testing
    )

    _create_staging_table()
    download_queue = asyncio.Queue(maxsize=3000)
    snowflake_queue = asyncio.Queue(maxsize=3000)

    latest_reporter_topic_datetimes = _get_latest_reporter_topic_snowflake_datetime()

    s3_filter = JasoosS3Filter(
        snowflake_latest_datetimes=latest_reporter_topic_datetimes,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
        data_interval_end=data_interval_end,
    )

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
    await asyncio.gather(*tasks)

    _insert_new_records_from_staging_table()


async def _generate_s3_prefixes_to_list(
    snowpipe_cutoff_datetime: datetime, s3_bucket_name: str, testing: bool
) -> List[str]:
    """Generates a list of prefixes that contain the events that need to be listed"""
    logger.info("Generating S3 prefixes to list...")
    reporters_topics_dates_s3 = await _get_reporters_topics_dates_s3(
        s3_bucket_name=s3_bucket_name, testing=testing
    )
    date_pruned_prefixes_to_list = _generate_date_pruned_s3_prefixes_to_list(
        reporters_topics_dates_s3=reporters_topics_dates_s3,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
    )
    return date_pruned_prefixes_to_list


async def _get_reporters_topics_dates_s3(
    s3_bucket_name: str, testing: bool
) -> List[Dict[str, List]]:
    """Get all the date prefixes for each of the reporter/topic prefixes"""
    reporters_topics = await _get_reporters_topics_s3(
        s3_bucket_name=s3_bucket_name, testing=testing
    )
    reporters_topics_prefixes = [
        f"{reporter}/{topic}" for reporter, topics in reporters_topics.items() for topic in topics
    ]
    logger.info(
        f"Getting reporters/topics/dates prefixes from S3 for {len(reporters_topics_prefixes)} "
        "reporters/topics..."
    )
    reporters_topics_dates = await async_list_prefixes_in_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters_topics_prefixes, testing=testing
    )
    return reporters_topics_dates


async def _get_reporters_topics_s3(s3_bucket_name: str, testing: str) -> List[Dict[str, List]]:
    """Get all the topic prefixes for each of the reporter prefixes in the bucket"""
    reporters = _get_reporters_s3(s3_bucket_name=s3_bucket_name)
    logger.info(f"Getting reporters/topics prefixes from S3 for {len(reporters)} reporters...")
    reporter_topics = await async_list_prefixes_in_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters, testing=testing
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
    reporters_topics_dates_s3: List[Dict[str, List]], snowpipe_cutoff_datetime: datetime
):
    """
    This removes all but the most recently loaded date prefixes onwards.
    We go back one hour out of precaution since the process that places
    the files in the prefixes likely generates the prefix slightly before
    making the call to place the object into S3. This ensures we get files that might
    have been placed in the previous date due to this potential latency around midnight.
    """
    logger.info("Pruning date prefixes that are not needed...")
    prefixes_to_list = []
    for reporter_topic in reporters_topics_dates_s3.keys():
        reporter_prefixes_to_list = [
            f"{reporter_topic}/{date}"
            for date in reporters_topics_dates_s3[reporter_topic]
            if datetime.strptime(date, "%Y-%m-%d").date()
            >= (
                _get_latest_reporter_topic_snowflake_datetime().get(
                    reporter_topic, snowpipe_cutoff_datetime
                )
                - timedelta(hours=1)
            ).date()
        ]
        prefixes_to_list.extend(reporter_prefixes_to_list)
    logger.info(
        "Discarded older date prefixes "
        f"{len([date for dates in reporters_topics_dates_s3.values() for date in dates])} -> "
        f"{len(prefixes_to_list)}"
    )
    return prefixes_to_list


@lru_cache()
def _get_latest_reporter_topic_snowflake_datetime() -> Dict[str, datetime]:
    sonder_snowflake = _get_sonder_snowflake()
    logger.info(
        "Getting the most recent S3 timestamps of previous ingested topic events from Snowflake..."
    )
    sql = (
        f"SELECT reporter, topic, version, MAX(LAST_MODIFIED_S3_DATETIME_UTC) AS MAX_DATE "
        f"FROM {os.environ['SNOWFLAKE_TABLE']} "
        f"WHERE LAST_MODIFIED_S3_DATETIME_UTC IS NOT NULL "
        f"GROUP BY reporter, topic, version"
    )
    snowflake_response = sonder_snowflake.ret_query(sql)
    reporter_topic_latest_datetime = {}
    for row in snowflake_response:
        reporter_topic_latest_datetime[
            f"{row['REPORTER']}/{row['TOPIC']}-{row['VERSION']}"
        ] = pytz.utc.localize(row["MAX_DATE"])

    return reporter_topic_latest_datetime


def _create_staging_table() -> None:
    sonder_snowflake = _get_sonder_snowflake()
    snowflake_table = os.getenv("SNOWFLAKE_TABLE").upper()
    snowflake_staging_table = f"{snowflake_table}_STAGING"
    create_staging_table_sql = (
        f"CREATE OR REPLACE TABLE {snowflake_staging_table} LIKE {snowflake_table} COPY GRANTS"
    )
    sonder_snowflake.execute(create_staging_table_sql)


def _insert_new_records_from_staging_table() -> None:
    """Boto3 S3's methods return the LastModified datetime only accurate down to the second.
    Since we get ~ 17 events per second, there is an issue with duplication. This method
    creates a staging table and inserts only new records to the live table.
    """
    sonder_snowflake = _get_sonder_snowflake()
    snowflake_table = os.getenv("SNOWFLAKE_TABLE").upper()
    snowflake_staging_table = f"{snowflake_table}_STAGING"
    parse_json_sql = (
        f"UPDATE {snowflake_staging_table} SET "
        "tags = parse_json(tags), payload = parse_json(payload)"
    )
    sonder_snowflake.execute(parse_json_sql)

    insert_new_records_sql = (
        f"INSERT INTO {snowflake_table} "
        f"SELECT source.* FROM {snowflake_staging_table} AS source "
        f"LEFT JOIN {snowflake_table} AS target "
        "ON source.message_id = target.message_id "
        f"WHERE target.message_id IS NULL"
    )
    sonder_snowflake.execute(insert_new_records_sql)


@lru_cache()
def _get_sonder_snowflake():
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    )
    return sonder_snowflake


@lru_cache()
def _get_s3_client():
    s3_client = boto3.client("s3")
    return s3_client


if __name__ == "__main__":
    main()
