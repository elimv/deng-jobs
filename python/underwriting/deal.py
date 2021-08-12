import io
import os
from botocore.credentials import ReadOnlyCredentials
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Dict, Type

from python.underwriting.google_sheets import GoogleSheets
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData

BASE_S3_KEY = "underwriting_models/results"


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_hook = AwsHook()
    aws_credentials = aws_hook.get_credentials(region_name="us-east-1")
    return aws_credentials


class Deal:
    def __init__(
        self,
        deal_id: int,
        url: str,
        most_recent_sheet_extraction_datetime: datetime,
        most_recent_sheet_updated_datetime: datetime,
        most_recent_underwriting_sheet_url: str,
        google_sheets_reader: GoogleSheets,
        underwriting_data_type: Type[BaseUnderwritingData],
    ):
        self.deal_id = deal_id
        self.url = url
        self._most_recent_sheet_extraction_datetime = most_recent_sheet_extraction_datetime
        self._most_recent_sheet_updated_datetime = most_recent_sheet_updated_datetime
        self._most_recent_underwriting_sheet_url = most_recent_underwriting_sheet_url
        self._underwriting_data = underwriting_data_type.from_google_sheet(
            deal_id=self.deal_id, url=url, google_sheets_reader=google_sheets_reader
        )

    def should_be_updated(self) -> bool:
        has_not_yet_been_extracted = self._most_recent_sheet_updated_datetime is None
        if has_not_yet_been_extracted:
            return True

        sheet_updated_since_last_extraction = (
            self._underwriting_data.last_updated_datetime > self._most_recent_sheet_updated_datetime
        )
        url_is_different_since_last_extraction = (
            self._underwriting_data.spreadsheet_url != self._most_recent_underwriting_sheet_url
        )
        return sheet_updated_since_last_extraction or url_is_different_since_last_extraction

    def __repr__(self):
        return f"Deal(deal_id={self.deal_id}, url={self.url})"

    @property
    def s3_bucket(self) -> str:
        return os.environ["S3_BUCKET"]

    @property
    def s3_key(self) -> str:
        extracted_datetime = self.extracted_datetime.isoformat()
        base_key = f"{BASE_S3_KEY}/deal-id_{self.deal_id}"
        file_name = (
            f"{self._underwriting_data.file_name_stem}_{self.deal_id}_{extracted_datetime}.csv"
        )
        s3_key = f"{base_key}/{file_name}"
        return s3_key

    def to_buffer(self) -> io.BytesIO:
        logger.info(f"Writing {self._underwriting_data.description} to CSV")
        buffer = io.BytesIO()

        comment = "\n".join(self.comment_lines) + "\n"
        buffer.write(comment.encode("utf-8"))
        buffer.write(self._underwriting_data.to_csv().encode("utf-8"))

        buffer.seek(0)
        return buffer

    @property
    def extracted_datetime(self) -> datetime:
        return self._underwriting_data.extracted_datetime

    @property
    def comment_lines(self):
        comment_lines = [
            f"# Extracted {self._underwriting_data.description} from Underwriting model",
            f"# Google Sheets URL: {self.url}",
            f"# Deal ID: {self.deal_id}",
            f"# Extracted datetime: {self.extracted_datetime.isoformat()}",
        ]
        return comment_lines

    def save_data_csv_to_s3(self):
        buffer = self.to_buffer()

        s3_hook = S3Hook()
        logger.info(f"Loading CSV to S3 (bucket={self.s3_bucket}, key={self.s3_key})")
        s3_hook.load_file_obj(buffer, bucket_name=self.s3_bucket, key=self.s3_key)

    def load_data_csv_from_s3_to_snowflake(
        self, sonder_snowflake: SonderSnowflake, table_schema: Dict[str, str]
    ):
        logger.info(
            f"Loading {self._underwriting_data.description} data "
            f"from S3 to Snowflake ({table_schema}"
        )

        additional_file_format = (
            f"SKIP_HEADER={len(self.comment_lines)+1} "
            "TRIM_SPACE=TRUE "
            "FIELD_OPTIONALLY_ENCLOSED_BY='\\042' "
            "NULL_IF=('NULL') "
        )

        aws_credentials = get_aws_credentials()
        sonder_snowflake.load_csv_from_s3(
            table_schema=table_schema,
            s3_bucket=self.s3_bucket,
            s3_key=self.s3_key,
            aws_key_id=aws_credentials.access_key,
            aws_secret_key=aws_credentials.secret_key,
            aws_session_token=aws_credentials.token,
            addl_file_format=additional_file_format,
        )
