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
        google_sheets_reader: GoogleSheets,
        underwriting_data_type: Type[BaseUnderwritingData],
        last_updated_datetime: datetime,
    ):
        self.deal_id = deal_id
        self.url = url
        self._underwriting_data = underwriting_data_type.from_google_sheet(
            deal_id=self.deal_id,
            url=url,
            last_updated_datetime=last_updated_datetime,
            google_sheets_reader=google_sheets_reader,
        )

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

    def load_data_to_snowflake(
        self, sonder_snowflake: SonderSnowflake, table_schema: Dict[str, str]
    ):
        logger.info(
            f"Loading {self._underwriting_data.description} data to Snowflake ({table_schema}"
        )

        sonder_snowflake.insert_from_df(
            df=self._underwriting_data.to_dataframe(),
            schema=table_schema,
            if_exists="append",
            method="multi",
            override_database=True,
        )
