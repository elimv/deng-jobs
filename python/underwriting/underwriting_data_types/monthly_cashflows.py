from __future__ import annotations

import pandas as pd

from python.underwriting import queries
from python.underwriting.google_sheets import serial_number_format_to_datetime
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import register

SQUARE_METRES_TO_SQUARE_FEET = 10.7639
GOOGLE_SHEET_COLUMN_DTYPES = {
    "Bedroom Count": "int",
    "Sleep Count": "int",
    "Quantity": "int",
    "Date": "float",
    "Stabilized 2019 RevPAR (static)": "float",
    "Scenario RevPAR Index (Baseline = 100%)": "float",
    "Seasonalized Occupancy": "float",
    "Seasonalized ADR": "float",
    "Booked Days": "float",
    "Total Checkouts": "float",
}


@register("Monthly Cashflows")
class MonthlyCashflows(BaseUnderwritingData):
    data_tab_name = "Export | Monthly Cash Flows By Floor Plan"
    description = "monthly cashflows by floorplan"
    file_name_stem = "monthly_cashflows_by_floorplan"
    snowflake_table_name = "FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN"
    create_table_sql = queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL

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

        for column_name in cleaned_df.columns:
            try:
                has_error_message = cleaned_df[column_name].str.startswith("#N/A").fillna(False)
                cleaned_df.loc[has_error_message, column_name] = pd.NA
            except AttributeError:
                pass
            dtype = GOOGLE_SHEET_COLUMN_DTYPES.get(column_name)
            if dtype is not None:
                cleaned_df[column_name] = cleaned_df[column_name].astype(dtype, errors="ignore")

        cleaned_df["Date"] = serial_number_format_to_datetime(cleaned_df["Date"])
        return cleaned_df

    @staticmethod
    def _standardize_data(data: pd.DataFrame) -> pd.DataFrame:
        conversion = 1.0
        if "Sqm" in data.columns:
            conversion = SQUARE_METRES_TO_SQUARE_FEET

        data = data.rename(columns={"Sqm": "Sqft"})

        try:
            data["Sqft"] = data["Sqft"].astype("float") * conversion
        except ValueError:
            data["Sqft"] = None

        return data
