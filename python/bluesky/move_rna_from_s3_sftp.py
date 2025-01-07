import boto3
import click
from datetime import datetime
from dengbase.logger import logger
from functools import lru_cache
from pathlib import Path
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
    existing_etags = get_existing_etags(report_name, destination_bucket)
    new_reports = get_new_reports(report_name, source_bucket, source_prefix, existing_etags)
    put_new_reports_in_destination_bucket(new_reports, source_bucket, destination_bucket)
    logger.info(f"RNA report '{report_name}' moved from S3 to SFTP")


def get_report_name_from_file_name(report_file_name: str) -> str:
    return report_file_name.split(".")[0]


def get_existing_etags(report_name: str, destination_bucket: str) -> set:
    logger.info(f"Getting list of e-tags/hashes for '{report_name}'")
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")

    existing_reports_paginator = object_paginator.paginate(
        Bucket=destination_bucket, Prefix=f"{DESTINATION_PREFIX}/{report_name}"
    )
    etags = set()
    for page in existing_reports_paginator:
        for object in page.get("Contents", []):
            etags.add(object["ETag"])

    return etags


def get_new_reports(
    report_name: str, source_bucket: str, source_prefix: str, existing_etags: set
) -> List[Dict]:
    new_reports = []
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    object_iterator = object_paginator.paginate(
        Bucket=source_bucket, Prefix=f"{source_prefix}/{report_name}"
    )
    for page in object_iterator:
        for s3_object in page.get("Contents", []):
            if s3_object["ETag"] not in existing_etags:
                new_reports.append(s3_object)
                logger.info(f"New report key found: s3://{source_bucket}/{s3_object['Key']}")
    return new_reports


def put_new_reports_in_destination_bucket(
    new_reports: List[Dict],
    source_bucket: str,
    destination_bucket: str,
):
    logger.info(
        f"Copying {len(new_reports)} new reports to destination bucket: {destination_bucket}"
    )
    s3_client = get_s3_client()
    for report in new_reports:
        report_name = Path(report["Key"]).name
        report_timestamp = report["LastModified"]
        source_report_key = report["Key"]
        destination_key = generate_destination_key(report_name, report_timestamp)
        s3_client.copy_object(
            Bucket=destination_bucket,
            Key=destination_key,
            CopySource={"Bucket": source_bucket, "Key": source_report_key},
        )
        logger.info(
            f"Report s3://{source_bucket}/{source_report_key} copied to "
            f"s3://{destination_bucket}/{destination_key}"
        )


def generate_destination_key(report_name: str, report_timestamp: datetime) -> str:
    report_date = report_timestamp.date().strftime("%Y-%m-%d")
    return (
        f"{DESTINATION_PREFIX}/{report_name}/{report_date}/"
        f"{report_name}_{report_timestamp.strftime('%Y_%m_%d_%H_%M_%S')}.csv"
    )


def generate_source_key(source_prefix: str, report_file_name: str) -> str:
    return f"{source_prefix}/{report_file_name}"


@lru_cache
def get_s3_client():
    return boto3.client("s3")
