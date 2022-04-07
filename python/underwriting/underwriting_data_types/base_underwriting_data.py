import abc
import csv
import pandas as pd
from datetime import datetime
from typing import List, Optional, Type, TypeVar

from python.underwriting.errors import UnderwritingSheetIsMissingTab
from python.underwriting.google_sheets import (
    Cell,
    CouldNotAccessSheetError,
    GoogleSheets,
    WorksheetTabNotFoundError,
    convert_cells_to_dataframe,
)

T = TypeVar("T", bound="BaseUnderwritingData")


class BaseUnderwritingData(abc.ABC):
    data_tab_name: str = NotImplemented
    description: str = NotImplemented
    file_name_stem: str = NotImplemented
    snowflake_table_name: str = NotImplemented
    create_table_sql: str = NotImplemented

    def __init__(self, deal_id: int, spreadsheet_url: str, last_updated_datetime: datetime):
        self.deal_id = deal_id
        self.extracted_datetime = datetime.utcnow()
        self.last_updated_datetime = last_updated_datetime
        self.spreadsheet_url = spreadsheet_url

        self._data: Optional[pd.DataFrame] = None

    @classmethod
    def from_google_sheet(
        cls: Type[T], deal_id: int, url: str, google_sheets_reader: GoogleSheets
    ) -> T:
        try:
            cells = google_sheets_reader.read_all_cells_from_spreadsheet_worksheet(
                spreadsheet_url=url, worksheet_tab_name=cls.data_tab_name
            )
        except WorksheetTabNotFoundError as exc:
            raise UnderwritingSheetIsMissingTab(
                f"Could not read sheet data from spreadsheet ({url})", tab_name=cls.data_tab_name
            ) from exc
        except CouldNotAccessSheetError:
            raise
        last_updated_datetime_utc = google_sheets_reader.get_last_updated_datetime(url)

        underwriting_data = cls(
            deal_id=deal_id, spreadsheet_url=url, last_updated_datetime=last_updated_datetime_utc
        )
        underwriting_data.load_data_from_cells(cells)
        return underwriting_data

    def to_csv(self) -> str:
        df = self.to_dataframe()
        csv_string = df.to_csv(index=False, quoting=csv.QUOTE_NONNUMERIC, na_rep="NULL")
        return csv_string

    def to_dataframe(self) -> pd.DataFrame:
        if self._data is None:
            raise ValueError("No underwriting data have been loaded!")
        df = self._data.copy(deep=True)
        return df

    def _add_metadata_columns_to_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        updated_df = df.copy(deep=True)

        # Add extra columns
        updated_df["deal_id"] = self.deal_id
        updated_df["extracted_datetime"] = self.extracted_datetime
        updated_df["last_updated_datetime"] = self.last_updated_datetime
        updated_df["link_to_underwriting"] = self.spreadsheet_url

        # Place new columns in expected places
        updated_df = updated_df[
            ["deal_id"]
            + df.columns.tolist()
            + ["extracted_datetime", "last_updated_datetime", "link_to_underwriting"]
        ]
        return updated_df

    @abc.abstractmethod
    def _standardize_data(self, data: pd.DataFrame) -> pd.DataFrame:
        pass

    @abc.abstractmethod
    def _clean_cells(self, cells: List[List[Cell]]) -> List[List[Cell]]:
        pass

    @abc.abstractmethod
    def _validate_cells(self, cells: List[List[Cell]]) -> None:
        pass

    def load_data_from_cells(self, cells: List[List[Cell]]) -> None:
        self._validate_cells(cells)
        clean_cells = self._clean_cells(cells)
        df = convert_cells_to_dataframe(clean_cells)
        standardized_data = self._standardize_data(df)
        data = self._add_metadata_columns_to_dataframe(standardized_data)
        self._data = data
