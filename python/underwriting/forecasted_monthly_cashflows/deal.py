import io
import os
from botocore.credentials import ReadOnlyCredentials
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake

from python.underwriting.forecasted_monthly_cashflows.google_sheets import GoogleSheets
from python.underwriting.forecasted_monthly_cashflows.monthly_cashflows import MonthlyCashflows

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
        google_sheets_reader: GoogleSheets,
    ):
        self.deal_id = deal_id
        self.url = url
        self._most_recent_sheet_extraction_datetime = most_recent_sheet_extraction_datetime
        self._most_recent_sheet_updated_datetime = most_recent_sheet_updated_datetime
        self._monthly_cashflows = MonthlyCashflows.from_google_sheet(
            deal_id=self.deal_id, url=url, google_sheets_reader=google_sheets_reader
        )

    def should_be_updated(self) -> bool:
        has_not_yet_been_extracted = self._most_recent_sheet_updated_datetime is None
        if has_not_yet_been_extracted:
            return True

        changed_since_last_extraction = (
            self._monthly_cashflows.last_updated_datetime > self._most_recent_sheet_updated_datetime
        )
        return changed_since_last_extraction

    def __repr__(self):
        return f"Deal(deal_id={self.deal_id}, url={self.url})"

    @property
    def s3_bucket(self) -> str:
        return os.environ["S3_BUCKET"]

    @property
    def s3_key(self) -> str:
        extracted_datetime = self.extracted_datetime.isoformat()
        base_key = f"{BASE_S3_KEY}/deal-id_{self.deal_id}"
        file_name = f"monthly_cashflows_by_floorplan_{self.deal_id}_{extracted_datetime}.csv"
        s3_key = f"{base_key}/{file_name}"
        return s3_key

    def to_buffer(self) -> io.BytesIO:
        logger.info("Writing monthly cashflows by floorplan to CSV")
        buffer = io.BytesIO()

        comment = "\n".join(self.comment_lines) + "\n"
        buffer.write(comment.encode("utf-8"))
        buffer.write(self._monthly_cashflows.to_csv().encode("utf-8"))

        buffer.seek(0)
        return buffer

    @property
    def extracted_datetime(self) -> datetime:
        return self._monthly_cashflows.extracted_datetime

    @property
    def comment_lines(self):
        comment_lines = [
            "# Extracted monthly cashflows by floor plan from Underwriting model",
            f"# Google Sheets URL: {self.url}",
            f"# Deal ID: {self.deal_id}",
            f"# Extracted datetime: {self.extracted_datetime.isoformat()}",
        ]
        return comment_lines

    def save_cashflows_csv_to_s3(self):
        buffer = self.to_buffer()

        s3_hook = S3Hook()
        logger.info(f"Loading CSV to S3 (bucket={self.s3_bucket}, key={self.s3_key})")
        s3_hook.load_file_obj(buffer, bucket_name=self.s3_bucket, key=self.s3_key)

    def load_cashflows_to_snowflake(self, sonder_snowflake: SonderSnowflake, table_schema):
        logger.info(f"Loading monthly cashflow data from S3 to Snowflake ({table_schema}")

        additional_file_format = (
            f"SKIP_HEADER={len(self.comment_lines)+1} "
            "TRIM_SPACE=TRUE "
            "FIELD_OPTIONALLY_ENCLOSED_BY='\\042'"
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
