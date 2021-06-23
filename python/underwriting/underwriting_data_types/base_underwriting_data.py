import abc
import pandas as pd
from datetime import datetime
from typing import Type, TypeVar

from python.underwriting.errors import UnderwritingSheetIsMissingTab
from python.underwriting.google_sheets import GoogleSheets, GoogleSheetsError

T = TypeVar("T", bound="BaseUnderwritingData")


class BaseUnderwritingData(abc.ABC):
    data_tab_name: str = NotImplemented
    description: str = NotImplemented
    file_name_stem: str = NotImplemented
    snowflake_table_name: str = NotImplemented
    create_table_sql: str = NotImplemented

    def __init__(self, deal_id: int, data: pd.DataFrame, last_updated_datetime: datetime):
        self.deal_id = deal_id
        self.extracted_datetime = datetime.utcnow()
        self.last_updated_datetime = last_updated_datetime

        standardized_data = self._standardize_data(data)
        self._data = self._add_metadata_columns_to_dataframe(standardized_data)

    @classmethod
    def from_google_sheet(
        cls: Type[T], deal_id: int, url: str, google_sheets_reader: GoogleSheets
    ) -> T:
        try:
            sheet_data = google_sheets_reader.read_sheet_as_dataframe(
                spreadsheet_url=url, worksheet_tab_name=cls.data_tab_name
            )
        except GoogleSheetsError as exc:
            raise UnderwritingSheetIsMissingTab(
                f"Could not read data from spreadsheet ({url})", tab_name=cls.data_tab_name
            ) from exc

        data = cls._clean_google_sheets_dataframe(sheet_data.dataframe)
        return cls(
            deal_id=deal_id,
            data=data,
            last_updated_datetime=sheet_data.last_updated_datetime_utc,
        )

    def to_csv(self) -> str:
        csv = self._data.to_csv(index=False)
        return csv

    def to_dataframe(self) -> pd.DataFrame:
        df = self._data.copy(deep=True)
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
    @abc.abstractmethod
    def _standardize_data(data: pd.DataFrame) -> pd.DataFrame:
        pass

    @staticmethod
    @abc.abstractmethod
    def _clean_google_sheets_dataframe(df: pd.DataFrame) -> pd.DataFrame:
        pass
