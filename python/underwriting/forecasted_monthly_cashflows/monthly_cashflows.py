from __future__ import annotations

import pandas as pd
from datetime import datetime

from python.underwriting.forecasted_monthly_cashflows.errors import UnderwritingSheetIsMissingTab
from python.underwriting.forecasted_monthly_cashflows.google_sheets import (
    GoogleSheets,
    GoogleSheetsError,
    serial_number_format_to_datetime,
)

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


class MonthlyCashflows:
    def __init__(self, deal_id: int, cashflow_df: pd.DataFrame, last_updated_datetime: datetime):
        self.deal_id = deal_id
        self.extracted_datetime = datetime.utcnow()
        self.last_updated_datetime = last_updated_datetime

        standardized_cashflow_df = self._standardize_cashflows(cashflow_df)
        self._cashflow_df = self._add_metadata_columns_to_dataframe(standardized_cashflow_df)

    @classmethod
    def from_google_sheet(
        cls, deal_id: int, url: str, google_sheets_reader: GoogleSheets
    ) -> MonthlyCashflows:
        try:
            sheet_data = google_sheets_reader.read_sheet_as_dataframe(
                spreadsheet_url=url, worksheet_tab_name=CASHFLOW_EXPORT_TAB
            )
        except GoogleSheetsError as exc:
            raise UnderwritingSheetIsMissingTab(
                f"Could not read data from spreadsheet ({url})", tab_name=CASHFLOW_EXPORT_TAB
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
