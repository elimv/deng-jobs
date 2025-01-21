from dataclasses import dataclass

import boto3
import click
import os
from datetime import date
from dengbase.logger import logger
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Self

from .exceptions.exceptions import MissingEnvironmentVariableError

DESTINATION_PREFIX = "raw/oracle"


@dataclass
class S3Report:
    key: str
    last_modified: date
    bucket: str

    @classmethod
    def from_s3_object(cls, s3_object: Dict, bucket: str) -> Self:
        return cls(
            key=s3_object["Key"], last_modified=s3_object["LastModified"].date(), bucket=bucket
        )

    @property
    def report_name(self) -> str:
        return Path(self.key).stem


@click.command()
@click.option("--report-file-name", required=True, help="Name of the report file")
def move_rna_from_s3_sftp(report_file_name: str):
    """
    Move RNA report from sFTP S3 to data lake S3.
    """
    source_bucket, source_prefix, destination_bucket = get_env_vars()

    report_name = get_report_name_from_file_name(report_file_name)
    existing_etags = get_existing_etags(report_name, destination_bucket)
    new_reports = get_new_reports(report_name, source_bucket, source_prefix, existing_etags)
    put_new_reports_in_destination_bucket(new_reports, destination_bucket)
    logger.info(f"RNA report '{report_name}' moved to '{destination_bucket}'")


def get_env_vars() -> tuple:
    source_bucket = os.getenv("SOURCE_BUCKET")
    if source_bucket is None:
        raise MissingEnvironmentVariableError("SOURCE_BUCKET environment variable is required")
    source_prefix = os.getenv("SOURCE_PREFIX")
    if source_prefix is None:
        raise MissingEnvironmentVariableError("SOURCE_PREFIX environment variable is required")
    source_prefix.replace("/", "")
    destination_bucket = os.getenv("DESTINATION_BUCKET")
    if destination_bucket is None:
        raise MissingEnvironmentVariableError("DESTINATION_BUCKET environment variable is required")
    return source_bucket, source_prefix, destination_bucket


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
) -> List[S3Report]:
    new_reports = []
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    object_iterator = object_paginator.paginate(
        Bucket=source_bucket, Prefix=f"{source_prefix}/{report_name}"
    )
    for page in object_iterator:
        for s3_object in page.get("Contents", []):
            if s3_object["ETag"] not in existing_etags:
                report = S3Report.from_s3_object(s3_object, page["Name"])
                new_reports.append(report)
                logger.info(f"New report key found: s3://{source_bucket}/{s3_object['Key']}")
    return new_reports


def put_new_reports_in_destination_bucket(
    new_reports: List[S3Report],
    destination_bucket: str,
):
    logger.info(
        f"Copying {len(new_reports)} new reports to destination bucket: {destination_bucket}"
    )
    s3_client = get_s3_client()
    for report in new_reports:
        report_file_name_suffix = Path(report.key).suffix
        destination_key = generate_destination_key(
            report.report_name, report_file_name_suffix, report.last_modified
        )
        s3_client.copy_object(
            Bucket=destination_bucket,
            Key=destination_key,
            CopySource={"Bucket": report.bucket, "Key": report.key},
        )
        logger.info(
            f"Report s3://{report.bucket}/{report.key} copied to "
            f"s3://{destination_bucket}/{destination_key}"
        )


def generate_destination_key(report_name: str, suffix: str, report_date: date) -> str:
    report_date_str = report_date.strftime("%Y-%m-%d")
    return f"{DESTINATION_PREFIX}/{report_name}/{report_date_str}/{report_name}.{suffix.strip('.')}"


@lru_cache
def get_s3_client():
    return boto3.client("s3")


if __name__ == "__main__":
    move_rna_from_s3_sftp()
