import boto3
import click
from datetime import datetime
from dengbase.logger import logger
from functools import lru_cache
from typing import Dict, List

DESTINATION_PREFIX = "raw/oracle"


@click.command()
@click.option("--report-file-name", required=True, help="Name of the report file")
@click.option("--source-bucket", required=True, help="Source S3 bucket name")
@click.option("--source-prefix", required=True, help="Source S3 prefix")
@click.option("--destination-bucket", required=True, help="Destination S3 bucket name")
def move_rna_from_s3_sftp(
    report_file_name: str, source_bucket: str, source_prefix: str, destination_bucket: str
):
    """
    Move RNA report from S3 to SFTP.
    """
    report_name = get_report_name_from_file_name(report_file_name)
    latest_synced_report_date = get_latest_synced_report_date(report_name, destination_bucket)
    new_report_keys = get_new_report_keys(
        report_name, source_bucket, source_prefix, latest_synced_report_date
    )
    put_new_reports_in_destination_bucket(new_report_keys, source_bucket, destination_bucket)
    logger.info(f"RNA report '{report_name}' moved from S3 to SFTP")


def get_report_name_from_file_name(report_file_name: str) -> str:
    return report_file_name.split(".")[0]


def get_latest_synced_report_date(report_name: str, destination_bucket: str) -> datetime | None:
    logger.info(f"Checking for latest synced report date for '{report_name}'")
    latest_synced_report_date = None
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    object_iterator = object_paginator.paginate(
        Bucket=destination_bucket, Prefix=f"{DESTINATION_PREFIX}/{report_name}"
    )
    common_prefixes = []
    for page in object_iterator:
        for common_prefix in page.get("CommonPrefixes", []):
            common_prefixes.append(common_prefix["Prefix"])

    dates_loaded = [common_prefix.split("/")[-1] for common_prefix in common_prefixes]
    if dates_loaded:
        latest_synced_report_date = max(
            [datetime.strptime(date, "%Y%m%d") for date in dates_loaded]
        )
        logger.info(f"Latest synced report date: {latest_synced_report_date}")
    else:
        logger.info(f"No reports for '{report_name}' synced yet")
    return latest_synced_report_date


def get_new_report_keys(
    report_name: str, source_bucket: str, source_prefix: str, latest_synced_report_date: datetime
) -> List[Dict[str, str]]:
    new_report_keys = []
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    object_iterator = object_paginator.paginate(
        Bucket=source_bucket, Prefix=f"{source_prefix}/{report_name}"
    )
    for page in object_iterator:
        for object in page.get("Contents", []):
            key = object["Key"]
            report_date = object["LastModified"]
            if latest_synced_report_date is None or report_date > latest_synced_report_date:
                report_info = {"report_date": report_date, "key": key, "report_name": report_name}
                new_report_keys.append(report_info)
                logger.info(f"New report key found: s3://{source_bucket}/{key}")

    return new_report_keys


def put_new_reports_in_destination_bucket(
    new_reports: List[Dict[str, str]],
    source_bucket: str,
    destination_bucket: str,
):
    logger.info(
        f"Copying {len(new_reports)} new reports to destination bucket: {destination_bucket}"
    )
    s3_client = get_s3_client()
    for report in new_reports:
        report_name = report["report_name"]
        report_date = report["report_date"]
        source_report_key = report["key"]
        destination_key = generate_destination_key(report_name, report_date)
        s3_client.copy_object(
            Bucket=destination_bucket,
            Key=destination_key,
            Source={"Bucket": source_bucket, "Key": source_report_key},
        )
        logger.info(
            f"Report s3://{source_bucket}/{source_report_key} copied to "
            f"s3://{destination_bucket}/{destination_key}"
        )


def generate_destination_key(report_name: str, report_date: str) -> str:
    return f"{DESTINATION_PREFIX}/{report_name}/{report_date}/{report_name}.csv"


def generate_source_key(source_prefix: str, report_file_name: str) -> str:
    return f"{source_prefix}/{report_file_name}"


@lru_cache
def get_s3_client():
    return boto3.client("s3")
