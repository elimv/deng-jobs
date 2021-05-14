from __future__ import annotations

import click
import io
import logging
import os
import pandas as pd
import snowflake
from botocore.credentials import ReadOnlyCredentials
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Iterable

from python.iadb import utils
from python.underwriting.forecasted_monthly_cashflows.google_sheets import (
    GoogleSheets,
    GoogleSheetsError,
    serial_number_format_to_datetime,
)

BASE_S3_KEY = "underwriting_models/results"
CASHFLOW_EXPORT_TAB = "Export | Monthly Cash Flows By Floor Plan"
SQUARE_METRES_TO_SQUARE_FEET = 10.7639

COLUMN_DTYPES = {
    "Bedroom Count": "int",
    "Sleep Count": "int",
    "Quantity": "int",
    "Date": "float",
    "Stabilized 2019 RevPAR (static)": "float",
    "Scenario RevPAR Index (Baseline = 100%)": "float",
}

UNDERWRITING_DEALS_SQL = """
WITH most_recent_cashflows AS (
    SELECT deal_id
        , extracted_datetime
        , last_updated_datetime
    FROM dwh_stage.ia_forecasting.forecasted_monthly_cashflows_by_floorplan
    QUALIFY row_number() OVER (
        PARTITION BY deal_id
        ORDER BY extracted_datetime DESC
               , last_updated_datetime DESC
    ) = 1
)
SELECT dim_deal.deal_id
     , city
     , add_time AS deal_add_time
     , building_address
     , link_to_underwriting
     , stage
     , status
     , num_units_deal
     , property_type
     , latitude
     , longitude
     , most_recent_cashflows.extracted_datetime AS most_recent_sheet_extraction_datetime
     , most_recent_cashflows.last_updated_datetime AS most_recent_sheet_updated_datetime
FROM prod_repl.core_data_models.dim_deal
LEFT JOIN most_recent_cashflows
    ON most_recent_cashflows.deal_id = dim_deal.deal_id
WHERE link_to_underwriting LIKE 'https://docs.google.com/spreadsheets/d/%'
  AND add_time IS NOT NULL
  AND status = 'won'
ORDER BY add_time DESC
"""

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
  deal_id NUMBER(38, 0),
  floorplan NUMBER(38, 0),
  bedroom_count NUMBER(38, 0),
  kitchen_type VARCHAR(32),
  sleep_count NUMBER(38, 0),
  total_units NUMBER(38, 0),
  surface_area_sqft FLOAT,
  month_number NUMBER(38, 0),
  month_start_date DATE,
  building_stabilized_2019_revpar_static FLOAT,
  covid_seasonalized_recovery_revpar_index FLOAT,
  scenario_revpar_index FLOAT,
  inflation_index FLOAT,
  ramp_revpar_index FLOAT,
  building_seasonalized_revpar FLOAT,
  seasonalized_occupancy FLOAT,
  seasonalized_adr FLOAT,
  bookable_days FLOAT,
  length_of_stay FLOAT,
  booked_days FLOAT,
  total_checkouts FLOAT,
  revenue FLOAT,
  currency_symbol VARCHAR(8),
  currency_code VARCHAR(8),
  extracted_datetime DATETIME,
  last_updated_datetime DATETIME
)
"""

logger.setLevel(logging.INFO)


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_hook = AwsHook()
    aws_credentials = aws_hook.get_credentials(region_name="us-east-1")
    return aws_credentials


class HasNoCashflowsExportTab(Exception):
    pass


class MonthlyCashflows:
    def __init__(self, deal_id: int, cashflow_df: pd.DataFrame, last_updated_datetime: datetime):
        self.deal_id = deal_id
        self.extracted_datetime = datetime.now()
        self.last_updated_datetime = last_updated_datetime

        standardized_cashflow_df = self._standardize_cashflows(cashflow_df)
        self._cashflow_df = self._add_metadata_columns_to_dataframe(standardized_cashflow_df)

    @classmethod
    def from_google_sheet(cls, deal_id: int, url: str) -> MonthlyCashflows:
        google_sheets = GoogleSheets()
        try:
            sheet_data = google_sheets.read_sheet_as_dataframe(
                spreadsheet_url=url, worksheet_tab_name=CASHFLOW_EXPORT_TAB
            )
        except GoogleSheetsError as exc:
            raise HasNoCashflowsExportTab(
                f"Could not read monthly cash flows data from spreadsheet ({url})"
            ) from exc

        df = cls._clean_google_sheets_dataframe(sheet_data.dataframe)
        return MonthlyCashflows(
            deal_id=deal_id,
            cashflow_df=df,
            last_updated_datetime=sheet_data.last_updated_datetime_utc,
        )

    @staticmethod
    def _clean_google_sheets_dataframe(df: pd.DataFrame) -> pd.DataFrame:
        cleaned_df = df.copy(deep=True)

        clean_column_name_mapping = {
            col: col.strip().replace("\n", " ") for col in cleaned_df.columns
        }
        clean_column_name_mapping["Month #"] = "Month Number"
        clean_column_name_mapping["Quantity Live"] = "Quantity"
        cleaned_df.rename(columns=clean_column_name_mapping, inplace=True)

        cleaned_df.drop(cleaned_df[cleaned_df["Date"] == "NULL"].index, inplace=True)
        cleaned_df.drop(
            cleaned_df[cleaned_df["Stabilized 2019 RevPAR (static)"] == ""].index, inplace=True
        )
        cleaned_df.drop(cleaned_df[cleaned_df["Quantity"] == 0].index, inplace=True)
        cleaned_df.dropna(axis="index", subset=["Date"], inplace=True)

        for column_name, dtype in COLUMN_DTYPES.items():
            cleaned_df[column_name] = cleaned_df[column_name].astype(dtype)

        cleaned_df["Date"] = serial_number_format_to_datetime(cleaned_df["Date"])
        return cleaned_df

    def to_csv(self) -> str:
        csv = self._cashflow_df.to_csv(index=False)
        return csv

    def to_dataframe(self) -> pd.DataFrame:
        df = self._cashflow_df.copy(deep=True)
        return df

    def _add_metadata_columns_to_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        updated_df = df.copy(deep=True)

        # Add extra columns
        updated_df["deal_id"] = self.deal_id
        updated_df["extracted_datetime"] = self.extracted_datetime
        updated_df["last_updated_datetime"] = self.last_updated_datetime

        # Place new columns in expected places
        updated_df = updated_df[
            ["deal_id"] + df.columns.tolist() + ["extracted_datetime", "last_updated_datetime"]
        ]
        return updated_df

    @staticmethod
    def _standardize_cashflows(cashflows: pd.DataFrame) -> pd.DataFrame:
        conversion = 1.0
        if "Sqm" in cashflows.columns:
            conversion = SQUARE_METRES_TO_SQUARE_FEET

        cashflows = cashflows.rename(columns={"Sqm": "Sqft"})

        try:
            cashflows["Sqft"] = cashflows["Sqft"].astype("float") * conversion
        except ValueError:
            cashflows["Sqft"] = None

        return cashflows


class Deal:
    def __init__(
        self,
        deal_id: int,
        url: str,
        most_recent_sheet_extraction_datetime: datetime,
        most_recent_sheet_updated_datetime: datetime,
    ):
        self.deal_id = deal_id
        self.url = url
        self._most_recent_sheet_extraction_datetime = most_recent_sheet_extraction_datetime
        self._most_recent_sheet_updated_datetime = most_recent_sheet_updated_datetime
        self._monthly_cashflows = MonthlyCashflows.from_google_sheet(deal_id=self.deal_id, url=url)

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


@click.command()
def main():
    sonder_snowflake = utils.get_sonder_snowflake_connection()

    table_schema = {
        "database": os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        "schema": "IA_FORECASTING",
        "tablename": "FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN",
    }

    create_table(sonder_snowflake, table_schema=table_schema)
    underwriting_deals = get_underwriting_urls_from_snowflake(sonder_snowflake)
    for deal in underwriting_deals:
        if not deal.should_be_updated():
            logger.info(f"Deal ({deal}) is already up to date. Skipping...")
            continue

        deal.save_cashflows_csv_to_s3()
        try:
            deal.load_cashflows_to_snowflake(sonder_snowflake, table_schema=table_schema)
        except snowflake.connector.ProgrammingError:
            logger.warning(f"Could not load deal data to Snowflake ({deal})")


def create_table(sonder_snowflake: SonderSnowflake, table_schema):
    full_table_name = (
        f"{table_schema['database']}.{table_schema['schema']}.{table_schema['tablename']}"
    )
    sonder_snowflake.execute(CREATE_TABLE_SQL, full_table_name)


def get_underwriting_urls_from_snowflake(sonder_snowflake: SonderSnowflake) -> Iterable[Deal]:
    rows = sonder_snowflake.ret_query(UNDERWRITING_DEALS_SQL)

    for row in rows:
        # Convert keys to lowercase
        deal_info = {key.lower(): value for key, value in row.items()}

        logger.info(f"Working on deal: ID={deal_info['deal_id']}")
        try:
            extracted_datetime = deal_info["most_recent_sheet_extraction_datetime"]
            sheet_updated_datetime = deal_info["most_recent_sheet_updated_datetime"]

            deal = Deal(
                deal_id=deal_info["deal_id"],
                url=deal_info["link_to_underwriting"],
                most_recent_sheet_extraction_datetime=extracted_datetime,
                most_recent_sheet_updated_datetime=sheet_updated_datetime,
            )
        except HasNoCashflowsExportTab:
            logger.warning(
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"doesn't have a tab named {CASHFLOW_EXPORT_TAB}. Skipping..."
            )
        else:
            yield deal


if __name__ == "__main__":
    main()
