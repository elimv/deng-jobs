import datetime
import pygsheets
import pytest
from typing import Any, Dict, List, Tuple

from python.underwriting import google_sheets


@pytest.fixture
def mock_google_sheets(mocker, monkeypatch):
    monkeypatch.setenv("UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT", "credentials JSON string")
    registered_worksheet_data: Dict[Tuple[str, str], List[List[Dict[str, Any]]]] = {}
    registered_spreadsheet_update_datetimes: Dict[str, datetime.datetime] = {}

    def register(
        *,
        spreadsheet_url: str,
        worksheet_tab_name: str,
        data: List[List[Dict[str, Any]]],
        last_updated_datetime: datetime.datetime,
    ):
        registered_worksheet_data[(spreadsheet_url, worksheet_tab_name)] = data
        registered_spreadsheet_update_datetimes[spreadsheet_url] = last_updated_datetime

    def mocked_read_all_cells_from_spreadsheet_worksheet(
        self, spreadsheet_url: str, worksheet_tab_name: str
    ):
        data = registered_worksheet_data[spreadsheet_url, worksheet_tab_name]
        pygsheets_cells = []
        for row_number, row_data in enumerate(data, 1):
            row_cells = []
            for column_number, cell_data in enumerate(row_data, 1):
                cell = pygsheets.Cell((row_number, column_number), cell_data=cell_data)
                row_cells.append(cell)
            pygsheets_cells.append(row_cells)
        cells = self._convert_cells(pygsheets_cells)
        return cells

    def mocked_get_last_updated_datetime(self, spreadsheet_url: str):
        last_updated_datetime = registered_spreadsheet_update_datetimes[spreadsheet_url]
        return last_updated_datetime

    mocker.patch.object(
        google_sheets.GoogleSheets,
        "get_last_updated_datetime",
        mocked_get_last_updated_datetime,
    )
    mocker.patch.object(
        google_sheets.GoogleSheets,
        "read_all_cells_from_spreadsheet_worksheet",
        mocked_read_all_cells_from_spreadsheet_worksheet,
    )
    mocker.patch.object(google_sheets.GoogleSheets, "__init__", return_value=None)

    google_sheets_reader = google_sheets.GoogleSheets(
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT"
    )
    google_sheets_reader.register = register
    return google_sheets_reader
