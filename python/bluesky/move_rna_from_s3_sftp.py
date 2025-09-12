from dataclasses import dataclass

import click
import os
from datetime import date
from dengbase.logger import logger
from pathlib import Path
from typing import Dict, List, Self

from python.bluesky import ORACLE_RNA_DESTINATION_PREFIX, generate_destination_key, get_s3_client
from python.bluesky.errors import MissingEnvironmentVariableError, NoNewReportsError
from python.bluesky.tagging.s3_tagging import S3ObjectTagger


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

    if not new_reports:
        error_message = (
            f"No new reports found for '{report_name}'."
            "The report may have already been processed."
        )
        logger.error(error_message)
        raise NoNewReportsError(error_message)

    put_new_reports_in_destination_bucket(new_reports, destination_bucket)
    logger.info(f"RNA report '{report_name}' moved to '{destination_bucket}'")


def get_env_vars() -> tuple:
    source_bucket = os.getenv("SOURCE_BUCKET")
    if source_bucket is None:
        raise MissingEnvironmentVariableError("SOURCE_BUCKET environment variable is required")
    source_prefix = os.getenv("SOURCE_PREFIX")
    if source_prefix is None:
        raise MissingEnvironmentVariableError("SOURCE_PREFIX environment variable is required")
    destination_bucket = os.getenv("DESTINATION_BUCKET")
    if destination_bucket is None:
        raise MissingEnvironmentVariableError("DESTINATION_BUCKET environment variable is required")
    return source_bucket, source_prefix, destination_bucket


def get_report_name_from_file_name(report_file_name: str) -> str:
    return report_file_name.split(".")[0]


def get_existing_etags(report_name: str, destination_bucket: str) -> set:
    logger.info(f"Getting list of existing source ETags from metadata for '{report_name}'")
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")

    existing_reports_paginator = object_paginator.paginate(
        Bucket=destination_bucket, Prefix=f"{ORACLE_RNA_DESTINATION_PREFIX}/{report_name}"
    )
    source_etags = set()

    for page in existing_reports_paginator:
        for object in page.get("Contents", []):
            key = object["Key"]
            try:
                tags_response = s3_client.get_object_tagging(Bucket=destination_bucket, Key=key)
                tags = {tag["Key"]: tag["Value"] for tag in tags_response.get("TagSet", [])}
                source_etag = tags.get("SourceETag")
                if source_etag:
                    source_etags.add(source_etag)
                    logger.info(f"Found existing SourceETag: {source_etag} for object: {key}")
                else:
                    logger.info(f"Object {key} has no SourceETag tag (legacy object)")
            except Exception as e:
                logger.info(f"Could not get tags for {key}: {e}")

    logger.info(f"Found {len(source_etags)} existing source ETags in destination bucket")
    return source_etags


def get_new_reports(
    report_name: str, source_bucket: str, source_prefix: str, existing_etags: set
) -> List[S3Report]:
    new_reports = []
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    search_prefix = f"{source_prefix}/{report_name}"
    logger.info(f"Searching source bucket '{source_bucket}' with prefix '{search_prefix}'")
    object_iterator = object_paginator.paginate(Bucket=source_bucket, Prefix=search_prefix)
    for page in object_iterator:
        contents = page.get("Contents", [])
        logger.info(f"Found {len(contents)} objects in source bucket page")
        for s3_object in contents:
            etag = s3_object["ETag"].strip('"')
            logger.info(f"Source object: {s3_object['Key']} | ETag: {etag}")
            logger.info(f"Existing source etags in destination: {existing_etags}")
            if etag not in existing_etags:
                report = S3Report.from_s3_object(s3_object, source_bucket)
                new_reports.append(report)
                logger.info(f"New report key found: s3://{source_bucket}/{s3_object['Key']}")
            else:
                logger.info(f"Report with source ETag {etag} already processed")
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
            report.report_name,
            report_file_name_suffix,
            report.last_modified,
            ORACLE_RNA_DESTINATION_PREFIX,
        )

        # Get source ETag before copying
        source_response = s3_client.head_object(Bucket=report.bucket, Key=report.key)
        source_etag = source_response["ETag"].strip('"')

        s3_client.copy_object(
            Bucket=destination_bucket,
            Key=destination_key,
            CopySource={"Bucket": report.bucket, "Key": report.key},
        )

        # Tag the destination object with the source ETag
        tagger = S3ObjectTagger(s3_client, destination_bucket, destination_key)
        tagger._merge_tags({"SourceETag": source_etag})

        logger.info(
            f"Report s3://{report.bucket}/{report.key} copied to "
            f"s3://{destination_bucket}/{destination_key}"
        )
        logger.info(f"Added SourceETag metadata: {source_etag}")


if __name__ == "__main__":
    move_rna_from_s3_sftp()
