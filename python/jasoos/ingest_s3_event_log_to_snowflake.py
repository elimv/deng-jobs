import boto3
import click
import json
import os
import pandas
import pytz
from datetime import datetime, timedelta, timezone
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from snowflake.connector.pandas_tools import write_pandas
from typing import Dict, List

from python.jasoos.async_s3.async_download import async_download_s3_keys
from python.jasoos.async_s3.async_list_objects import async_list_s3_prefixes

# The files that need to be ingested have the following S3 key path hierarchy:
# bucket:[event]/[sub_event]/[date]/[files_to_be_ingested]


def localize_snowpipe_cutoff_to_utc(ctx, param, value):
    if not value.tzinfo:
        return pytz.utc.localize(value)
    else:
        return value


@click.command()
@click.option("--bucket", required=True, help="S3 bucket name")
@click.option(
    "--snowpipe-cutoff-datetime",
    required=False,
    default=datetime.now(timezone.utc) - timedelta(hours=1),
    callback=localize_snowpipe_cutoff_to_utc,
    type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S"]),
    help=(
        "The date to be used when running the job for the first time since the Snowpipe ingestion "
        "did not write LastModified datetimes of the S3 objects to the DB. In the format "
        "YYYY-MM-DDTHH:MM:SS"
    ),
)
@click.option(
    "--data-interval-end",
    required=False,
    default=datetime.now(timezone.utc),
    type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S%z"]),
    help=(
        "The datetime representing the maximum timestamp the data can have "
        "to ensure that we are scanning for data that has already landed in "
        "S3 prior to the start of the job. "
        "Gets passed down as an Airflow variable {{ data_interval_end }}. "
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
    if testing:
        assert os.getenv("ALLY_ENVIRONMENT") in ("development", "local")

    s3_prefixes_to_list = _generate_s3_prefixes_to_list(
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime, s3_bucket_name=bucket
    )

    logger.info(f"Getting list of keys from {len(s3_prefixes_to_list)} prefixes")
    s3_keys_in_relevant_date_prefixes = async_list_s3_prefixes(
        s3_bucket=bucket, s3_key_prefixes=s3_prefixes_to_list, testing=testing
    )
    s3_keys_to_download = _filter_keys_to_download(
        s3_keys_in_relevant_date_prefixes=s3_keys_in_relevant_date_prefixes,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
        data_interval_end=data_interval_end,
    )
    logger.info(
        f"Found {len(s3_keys_to_download)} (mostly) new files in the date prefixes. Downloading..."
    )
    downloaded_s3_objects = async_download_s3_keys(s3_bucket=bucket, s3_keys=s3_keys_to_download)
    dataframe_to_load_to_snowflake = _generate_dataframe_from_downloads(downloaded_s3_objects)
    _load_to_snowflake(dataframe=dataframe_to_load_to_snowflake)


def _filter_keys_to_download(
    s3_keys_in_relevant_date_prefixes: Dict[str, list],
    snowpipe_cutoff_datetime: datetime,
    data_interval_end: datetime,
) -> List[str]:
    s3_keys_to_download = []
    for prefix, children in s3_keys_in_relevant_date_prefixes.items():
        reporter_topic = "/".join(prefix.split("/")[0:2])
        prefix_keys_to_download = [
            child["key"]
            for child in children
            if child["last_modified"]
            >= _get_latest_reporter_topic_snowflake_datetime(
                reporter_topic, snowpipe_cutoff_datetime
            )
            and child["last_modified"] < data_interval_end
        ]
        s3_keys_to_download.extend(prefix_keys_to_download)
    return s3_keys_to_download


def _get_latest_reporter_topic_snowflake_datetime(
    reporter_topic: str, snowpipe_cuttoff_datetime: datetime
) -> datetime:
    snowflake_datetimes = _get_snowflake_latest_datetimes()
    latest_reporter_topic_datetime = snowflake_datetimes.get(
        reporter_topic, snowpipe_cuttoff_datetime
    )
    return latest_reporter_topic_datetime


@lru_cache
def _get_snowflake_latest_datetimes() -> Dict[str, datetime]:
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


def _generate_s3_prefixes_to_list(
    snowpipe_cutoff_datetime: datetime,
    s3_bucket_name: str,
) -> List[str]:
    """Generates a list of prefixes that contain the events that need to be listed"""
    logger.info("Generating S3 prefixes to list...")
    reporters_topics_dates_s3 = _get_reporters_topics_dates_s3(s3_bucket_name=s3_bucket_name)
    date_pruned_prefixes_to_list = _generate_date_pruned_s3_prefixes_to_list(
        reporters_topics_dates_s3=reporters_topics_dates_s3,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
    )
    return date_pruned_prefixes_to_list


def _get_reporters_topics_dates_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    """Get all the date prefixes for each of the reporter/topic prefixes"""
    reporters_topics = _get_reporters_topics_s3(s3_bucket_name=s3_bucket_name)
    reporters_topics_prefixes = [
        f"{reporter}/{topic}" for reporter, topics in reporters_topics.items() for topic in topics
    ]
    logger.info(
        f"Getting reporters/topics/dates prefixes from S3 for {len(reporters_topics_prefixes)} "
        "reporters/topics..."
    )
    reporters_topics_dates = async_list_s3_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters_topics_prefixes
    )
    return reporters_topics_dates


def _get_reporters_topics_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    """Get all the topic prefixes for each of the reporter prefixes in the bucket"""
    reporters = _get_reporters_s3(s3_bucket_name=s3_bucket_name)
    logger.info(f"Getting reporters/topics prefixes from S3 for {len(reporters)} reporters...")
    reporter_topics = async_list_s3_prefixes(s3_bucket=s3_bucket_name, s3_key_prefixes=reporters)
    return reporter_topics


def _get_reporters_s3(s3_bucket_name: str) -> List:
    """Get all the reporter prefixes in the bucket"""
    s3_client = _get_s3_client()
    logger.info("Getting reporter prefixes from S3...")
    result = s3_client.list_objects_v2(Bucket=s3_bucket_name, Delimiter="/")
    reporter_prefixes = [event["Prefix"].rstrip("/") for event in result.get("CommonPrefixes", [])]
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
                _get_latest_reporter_topic_snowflake_datetime(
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


def _generate_dataframe_from_downloads(downloaded_s3_objects: List[Dict]) -> List[Dict]:
    dataframe_records = []
    for item in downloaded_s3_objects:
        json_event = json.loads(item["bytes"])
        dataframe_records.append(
            {
                "FILE_NAME": item["s3_key"],
                "MESSAGE_ID": json_event["messageId"],
                "TIMESTAMP": json_event["timestamp"],
                "TOPIC": json_event["topic"],
                "REPORTER": json_event["reporter"],
                "TAGS": json.dumps(json_event["tags"]),
                "VERSION": json_event["version"],
                "PAYLOAD": json.dumps(json.loads(json_event["details"])),
                "LAST_MODIFIED_S3_DATETIME_UTC": item["last_modified"],
            }
        )
    dataframe = pandas.DataFrame.from_records(dataframe_records)
    return dataframe


def _load_to_snowflake(dataframe: pandas.DataFrame) -> None:
    """Boto3 S3's methods return the LastModified datetime only accurate down to the second.
    Since we get ~ 17 events per second, there is an issue with duplication. This method
    creates a staging table and inserts only new records to the live table.
    """
    snowflake_table = os.getenv("SNOWFLAKE_TABLE").upper()
    snowflake_staging_table = f'{os.getenv("SNOWFLAKE_TABLE").upper()}_STAGING'
    sonder_snowflake = _get_sonder_snowflake()

    create_staging_table_sql = (
        f"CREATE OR REPLACE TABLE {snowflake_staging_table} LIKE {snowflake_table} COPY GRANTS"
    )
    sonder_snowflake.execute(create_staging_table_sql)

    write_pandas(df=dataframe, conn=sonder_snowflake.ctx, table_name=snowflake_staging_table)

    parse_json_sql = (
        f"UPDATE {snowflake_staging_table} SET "
        "tags = parse_json(tags), payload = parse_json(payload)"
    )
    sonder_snowflake.execute(parse_json_sql)

    insert_new_records_sql = (
        f"INSERT INTO {snowflake_table} "
        f"SELECT source.* FROM {snowflake_staging_table} AS source "
        f"LEFT JOIN {snowflake_table} AS target ON source.message_id = target.message_id "
        f"WHERE target.message_id IS NULL"
    )
    sonder_snowflake.execute(insert_new_records_sql)


@lru_cache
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


@lru_cache
def _get_s3_client():
    s3_client = boto3.client("s3")
    return s3_client


if __name__ == "__main__":
    main()
