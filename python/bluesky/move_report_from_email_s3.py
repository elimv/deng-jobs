from dataclasses import dataclass

import click
import email
import email.errors
import os
import re
from datetime import date, datetime, timezone
from dengbase.logger import logger
from email.message import Message
from pathlib import Path
from typing import Dict, List, Self, Tuple

from python.bluesky import (
    MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
    generate_destination_key,
    get_s3_client,
)
from python.bluesky.errors import MissingEnvironmentVariableError, NoEmailsForReportDate

ALLOWED_ATTACHMENT_SUFFIXES = [".csv", ".xlsx"]


@dataclass
class S3Report:
    key: str
    last_modified: datetime
    bucket: str

    @classmethod
    def from_s3_object(cls, s3_object: Dict, bucket: str) -> Self:
        return cls(key=s3_object["Key"], last_modified=s3_object["LastModified"], bucket=bucket)

    @property
    def report_name(self) -> str:
        return Path(self.key).stem


@click.command()
@click.option(
    "--report-name",
    required=True,
    help="Name of the report file in the email attachment",
)
@click.option(
    "--report-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"]),
    default=lambda: datetime.now(timezone.utc),
    help="Report date in YYYY-MM-DD format",
    callback=lambda ctx, param, value: value.date(),
)
def move_report_from_ses_s3(report_name: str, report_date: date):
    """
    Move report from SES S3 to data lake S3.
    The report is expected to be in the first email attachment.
    """
    report_name = report_name.lower()

    source_bucket, source_prefix, destination_bucket = _get_env_vars()
    logger.info(f"Local variables: {locals()}")
    report_email_keys = _get_report_email_keys_for_report_date(
        source_bucket, source_prefix, report_date
    )
    if not report_email_keys:
        raise NoEmailsForReportDate(f"No emails found for {report_date}")
    report_bytes, report_file_name = _get_most_recent_report_attachment(
        report_email_keys, report_name
    )
    destination_key = generate_destination_key(
        report_name,
        Path(report_file_name).suffix,
        report_date,
        MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
    )
    _put_report_in_destination_bucket(destination_bucket, destination_key, report_bytes)


def _get_env_vars() -> tuple:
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


def _get_report_email_keys_for_report_date(
    source_bucket: str, source_prefix: str, report_date: date
) -> List[S3Report]:
    s3_client = get_s3_client()
    object_paginator = s3_client.get_paginator("list_objects_v2")
    object_iterator = object_paginator.paginate(Bucket=source_bucket, Prefix=source_prefix)
    keys = []
    logger.info(f"Looking for emails for {report_date} in s3://{source_bucket}/{source_prefix}")
    for page in object_iterator:
        for s3_object in page.get("Contents", []):
            if s3_object["LastModified"].date() == report_date:
                keys.append(S3Report.from_s3_object(s3_object, source_bucket))
                logger.info(f"Found email key: s3://{source_bucket}/{s3_object['Key']}")
    return keys


def _remove_type_text_from_email_string(email_string: str) -> str:
    return re.sub(r"^.*TYPE=TEXT.*\n?", "", email_string, flags=re.MULTILINE)


def _is_csv_attachment(part: Message, report_name: str) -> bool:
    content_type = part.get_content_type().lower()
    filename = (part.get_filename() or "").lower()

    # Marriott uses "text/*" content type with CSV filename
    return ("text/*" in content_type and Path(filename).stem.lower() == report_name) or Path(
        filename
    ).suffix in ALLOWED_ATTACHMENT_SUFFIXES


def _get_most_recent_report_attachment(
    report_email_keys: List[S3Report], report_name: str
) -> Tuple[bytes, str]:  # type: ignore
    """
    Get the most recent email attachment that matches the report name for the report name.
    """
    report_email_keys.sort(key=lambda key: key.last_modified, reverse=True)
    s3_client = get_s3_client()
    for report_email in report_email_keys:
        response = s3_client.get_object(Bucket=report_email.bucket, Key=report_email.key)
        email_bytes = response["Body"].read()
        email_string = email_bytes.decode("utf-8")
        # TYPE=TEXT breaks the email parsing, so we remove it from the email string
        email_string_fixed = _remove_type_text_from_email_string(email_string)
        try:
            email_object = email.message_from_string(email_string_fixed)
        except email.errors.MessageError:
            logger.error(f"Could not parse email {report_email.key}")
            continue
        for part in email_object.walk():
            if part.get_content_maintype() == "multipart":
                continue
            if _is_csv_attachment(part, report_name):
                attachment_file_name = part.get_filename()
                logger.info(
                    f"Found attachment for '{report_name}' report in s3: {report_email.key}"
                )
                logger.info(f"Attachment file name: {attachment_file_name}")
                return part.get_payload(decode=True), attachment_file_name  # type: ignore
            else:
                pass
    raise FileNotFoundError(f"No attachment found for {report_name} in emails")


def _put_report_in_destination_bucket(
    destination_bucket: str,
    key: str,
    report_bytes: bytes,
) -> None:
    logger.info(f"Copying {key} reports to destination bucket: {destination_bucket}")
    s3_client = get_s3_client()
    s3_client.put_object(Bucket=destination_bucket, Key=key, Body=report_bytes)
    logger.info(f"Report copied to s3://{destination_bucket}/{key}")


if __name__ == "__main__":
    move_report_from_ses_s3()
