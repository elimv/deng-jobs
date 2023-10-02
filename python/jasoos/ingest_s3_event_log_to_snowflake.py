import boto3
import click
import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.logger import logger
from typing import Generator, List, Set, Dict, Union
from python.jasoos.async_s3.async_download import async_download_s3_keys
from python.jasoos.async_s3.async_list_objects import async_list_s3_prefixes
from utils.date_prefix_generator import DatePrefixGenerator
import os
import pandas
from functools import lru_cache

# The files that need to be ingested have the following S3 key path hierarchy:
# bucket:[event]/[sub_event]/[date]/[files_to_be_ingested]

TABLE_COLUMN_MAPPING = {
    "messageId": "message_id",
}


@click.command()
@click.option("--bucket", required=True, default="jasoos-main-production", help="S3 bucket name")
@click.option("--snowflake-account", required=True, default="test", help="Snowflake account URL")
@click.option("--snowflake-username", required=True, default="test", help="Snowflake username")
@click.option("--snowflake-password", required=True, default="test", help="Snowflake password")
@click.option(
    "--snowflake-database", required=True, default="test", help="Snowflake target database"
)
@click.option("--snowflake-schema", required=True, default="test", help="Snowflake target schema")
@click.option("--snowflake-table", required=True, default="test", help="Snowflake target table")
@click.option(
    "--snowpipe-cutoff-datetime",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%dT%H:%M:%S"]),
    help='The priming date to be used when transitioning to this job from Snowpipe in the format "YYYY-MM-DDTHH:MM:SS"',
)
def main(
    bucket: str,
    snowflake_account: str,
    snowflake_username: str,
    snowflake_password: str,
    snowflake_database: str,
    snowflake_schema: str,
    snowflake_table: str,
    snowpipe_cutoff_datetime: datetime.datetime,
) -> None:

    # construct s3 prefixes to list
    s3_prefixes_to_list = _generate_s3_prefixes_to_list(
        s3_bucket_name=bucket,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
    )
    s3_keys = async_list_s3_prefixes(s3_bucket=bucket, s3_key_prefixes=s3_prefixes_to_list)
    breakpoint()
    logger.info(f"Found {len(s3_keys)} files to load to Snowflake")

    # downloaded_s3_objects = async_download_s3_keys(s3_bucket=available, s3_keys=s3_keys_to_download)


def _generate_s3_prefixes_to_list(
    s3_bucket_name: str,
    snowpipe_cutoff_datetime,
):
    logger.info("Generating S3 prefixes to list...")
    reporters_topics_dates_s3 = _get_reporters_topics_dates_s3(s3_bucket_name=s3_bucket_name)
    date_pruned_prefixes_to_list = _generate_date_pruned_s3_prefixes_to_list(
        reporters_topics_dates_s3=reporters_topics_dates_s3,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
    )
    return date_pruned_prefixes_to_list


def _generate_date_pruned_s3_prefixes_to_list(
    reporters_topics_dates_s3: List[Dict[str, List]], snowpipe_cutoff_datetime: datetime.datetime
):
    reporters_topics_ingested_latest_datetimes = _get_snowflake_topic_latest_datetimes()

    date_prefix_generator = DatePrefixGenerator(
        reporters_topics_dates_s3=reporters_topics_dates_s3,
        reporters_topics_ingested_latest_datetimes=reporters_topics_ingested_latest_datetimes,
        snowpipe_cutoff_datetime=snowpipe_cutoff_datetime,
    )

    prefixes_to_list = []
    for reporter_topic in reporters_topics_dates_s3.keys():
        reporter_prefixes_to_list = [
            f"{reporter_topic}/{date}"
            for date in date_prefix_generator.generate_reporter_topic_searchable_date_range(
                reporter_topic=reporter_topic
            )
        ]
        prefixes_to_list.extend(reporter_prefixes_to_list)

    return prefixes_to_list


def _get_reporters_topics_dates_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    reporters_topics = _get_reporters_topics_s3(s3_bucket_name=s3_bucket_name)
    reporters_topics_prefixes = [
        f"{reporter}/{topic}" for reporter, topics in reporters_topics.items() for topic in topics
    ]
    reporters_topics_dates = async_list_s3_prefixes(
        s3_bucket=s3_bucket_name, s3_key_prefixes=reporters_topics_prefixes
    )
    return reporters_topics_dates


def _get_reporters_topics_s3(s3_bucket_name: str) -> List[Dict[str, List]]:
    """Get all the topic prefixes for all the report prefixes in the bucket"""
    logger.info(f"Getting reporter topics...")
    reporters = _get_reporters_s3(s3_bucket_name=s3_bucket_name)
    reporter_topics = async_list_s3_prefixes(s3_bucket=s3_bucket_name, s3_key_prefixes=reporters)
    return reporter_topics


def _get_reporters_s3(s3_bucket_name: str) -> List:
    """Get all the reporter prefixes in the bucket"""
    s3_client = _get_s3_client()
    logger.info("Fetching reporter prefixes from S3...")
    result = s3_client.list_objects_v2(Bucket=s3_bucket_name, Delimiter="/")
    reporter_prefixes = [event["Prefix"].rstrip("/") for event in result.get("CommonPrefixes", [])]
    logger.info(f"Fetched reporters in bucket: {s3_bucket_name}")
    return reporter_prefixes


def get_files_for_data_interval(
    bucket: str,
    prefix: str,
    s3,
    prev_run_end: datetime.datetime,
    current_run_end: datetime.datetime,
) -> List[str]:
    """Filter the files in each date folder to only load the ones that fall within the data interval times"""
    paginator = s3.get_paginator("list_objects_v2")
    files = []
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        if "Contents" in page:
            file_keys = [
                item["Key"]
                for item in page["Contents"]
                if prev_run_end <= item["LastModified"].replace(tzinfo=None) < current_run_end
            ]
            files.extend(file_keys)
    return files


def get_files_to_ingest(
    bucket: str,
    event_name: str,
    sub_event_name: str,
    date_keys: List[str],
    s3,
    prev_run_end_datetime: datetime.datetime,
    current_run_end_datetime: datetime.datetime,
) -> List[str]:
    """Get a list of all the files that need to be downloaded from S3"""
    logger.info(
        f"Getting files to ingest for event '{event_name}' and sub-event '{sub_event_name}'"
    )
    files = []
    for date_key in date_keys:
        prefix = f"{event_name}/{sub_event_name}/{date_key}/"
        files.extend(
            get_files_for_data_interval(
                bucket, prefix, s3, prev_run_end_datetime, current_run_end_datetime
            )
        )
    logger.info(
        f"Found {len(files)} files for event '{event_name}' and sub-event '{sub_event_name}'"
    )
    return files


def _get_snowflake_topic_latest_datetimes() -> Dict[str, datetime.datetime]:
    sonder_snowflake = _get_sonder_snowflake()
    logger.info(
        f"Getting the most recent S3 timestamps of previous ingested topic events from Snowflake..."
    )
    sql = (
        f"SELECT reporter, topic, version, MAX(LAST_MODIFIED_S3_DATETIME_UTC) AS MAX_DATE "
        f"FROM {os.environ['SNOWFLAKE_TABLE']} "
        f"GROUP BY reporter, topic, version"
    )
    snowflake_response = sonder_snowflake.ret_query(sql)
    reporter_topic_latest_datetime = {}
    for row in snowflake_response:
        reporter_topic_latest_datetime[
            f"{row['REPORTER']}/{row['TOPIC']}-{row['VERSION']}"
        ] = row.get("MAX_DATE")

    return reporter_topic_latest_datetime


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
