import dataclasses

import datetime
import dateutil.parser
import googleapiclient.errors
import json
import os
import pandas as pd
import pygsheets
import re
from dengbase.logger import logger
from google.oauth2 import service_account
from googleapiclient.discovery import build
from typing import Dict, List, NamedTuple, Optional, Union
from urllib.parse import urlparse

REQUIRED_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


class GoogleSheetsData(NamedTuple):
    dataframe: pd.DataFrame
    last_updated_datetime_utc: datetime.datetime


class GoogleSheetsError(Exception):
    pass


class CellContainsAnError(GoogleSheetsError):
    pass


class WorksheetTabNotFoundError(GoogleSheetsError):
    pass


class CouldNotAccessSheetError(GoogleSheetsError):
    pass


@dataclasses.dataclass
class Cell:
    value: Optional[Union[str, bool, int, float, datetime.datetime]]
    formatted_value: Optional[str]
    link: Optional[str]
    error: Optional[Dict[str, str]]

    @property
    def is_hyperlink(self) -> bool:
        return self.link is not None

    def update(
        self,
        value: Optional[Union[str, bool, int, float, datetime.datetime]],
        formatted_value: Optional[str] = None,
        link: Optional[str] = None,
        error: Optional[Dict[str, str]] = None,
    ):
        self.value = value
        if formatted_value is None:
            formatted_value = str(value) if value is not None else None
        self.formatted_value = formatted_value
        self.link = link
        self.error = error

    def raise_for_error(self) -> None:
        if self.error is not None:
            error_message = self.error.get("message")
            raise CellContainsAnError(
                f"Cell contains {self.error['type']} error: {error_message!r}"
            )

    @classmethod
    def from_pygsheets_cell(cls, pygsheet_cell: pygsheets.Cell) -> "Cell":
        if pygsheet_cell.text_format is not None:
            url = pygsheet_cell.text_format.get("link", {}).get("uri")
        else:
            url = None

        value = pygsheet_cell.value_unformatted
        error = None
        if isinstance(value, dict):
            error = value
            value = None
        return cls(value=value, formatted_value=pygsheet_cell.value, link=url, error=error)


class GoogleSheets:
    def __init__(self, service_account_env_var_name: str):
        self.client = pygsheets.authorize(
            service_account_env_var=service_account_env_var_name,
            scopes=REQUIRED_SCOPES,
            seconds_per_quota=60,
        )
        self._credentials = self._create_credentials(
            service_account_env_var=service_account_env_var_name
        )
        self.drive = build("drive", "v3", credentials=self._credentials, cache_discovery=False)

    def get_last_updated_datetime(self, spreadsheet_url: str):
        sheet_id = get_spreadsheet_id_from_url(spreadsheet_url)
        last_updated_datetime = self.get_updated_datetime(sheet_id)
        last_updated_datetime.astimezone(datetime.timezone.utc)
        last_updated_datetime_utc = last_updated_datetime.replace(tzinfo=None)
        return last_updated_datetime_utc

    def read_all_cells_from_spreadsheet_worksheet(
        self, spreadsheet_url: str, worksheet_tab_name: str
    ) -> List[List[Cell]]:
        sheet = self._read_spreadsheet(spreadsheet_url)
        worksheet = self._read_worksheet(sheet, worksheet_tab_name=worksheet_tab_name)
        cells = self._read_all_cells(worksheet)
        return cells

    def _read_spreadsheet(self, spreadsheet_url: str) -> pygsheets.Spreadsheet:
        logger.info(f"Reading Google Sheet (URL={spreadsheet_url})")
        try:
            sheet = self.client.open_by_url(spreadsheet_url)
        except googleapiclient.errors.HttpError as exc:
            logger.warning(f"Could not access Google sheet ({spreadsheet_url})")
            raise CouldNotAccessSheetError(
                f"Could not access Google sheet ({spreadsheet_url}): {exc}"
            )
        return sheet

    @staticmethod
    def _read_worksheet(
        sheet: pygsheets.Spreadsheet, worksheet_tab_name: str
    ) -> pygsheets.Worksheet:
        logger.info(f"Reading worksheet (worksheet_tab_name={worksheet_tab_name})")

        try:
            worksheet = sheet.worksheet_by_title(worksheet_tab_name)
        except pygsheets.exceptions.WorksheetNotFound:
            logger.warning(f"Could not find worksheet called '{worksheet_tab_name}'!")
            raise WorksheetTabNotFoundError(
                f"Could not find worksheet called '{worksheet_tab_name}'!"
            )
        return worksheet

    @staticmethod
    def _create_credentials(service_account_env_var: str) -> service_account.Credentials:
        service_account_info = json.loads(os.environ[service_account_env_var])
        credentials = service_account.Credentials.from_service_account_info(
            service_account_info, scopes=REQUIRED_SCOPES
        )
        return credentials

    def get_updated_datetime(self, file_id: str) -> datetime.datetime:
        api_request = self.drive.files().get(
            fileId=file_id, supportsAllDrives=True, fields="modifiedTime"
        )
        response = api_request.execute()
        last_updated_datetime = dateutil.parser.parse(response["modifiedTime"])
        return last_updated_datetime

    def _read_all_cells(self, worksheet: pygsheets.Worksheet) -> List[List[Cell]]:
        pygsheets_cells = worksheet.get_all_values(returnas="cell")
        cells = self._convert_cells(pygsheets_cells)
        return cells

    @staticmethod
    def _convert_cells(pygsheets_cells: List[List[pygsheets.Cell]]) -> List[List[Cell]]:
        output = []
        for row in pygsheets_cells:
            output_row = []
            for pygsheet_cell in row:
                cell = Cell.from_pygsheets_cell(pygsheet_cell)
                output_row.append(cell)
            output.append(output_row)
        return output


def convert_cells_to_dataframe(
    cells: List[List[Cell]], use_hyperlink_urls: bool = True
) -> pd.DataFrame:
    """Return a dataframe consisting of the unformatted values from the cells

    :param cells: A matrix (list of lists) of pygsheet Cell objects
    :param use_hyperlink_urls: If True, the value of cells containing a hyperlink will be
        the URL. If False, the value will be the link text.
    :return: A pandas DataFrame
    """
    data = []
    for row in cells:
        row_data = [_get_cell_value(cell, use_hyperlink_urls) for cell in row]
        data.append(row_data)

    header = data.pop(0)
    df = pd.DataFrame(columns=header, data=data)
    return df


def _get_cell_value(cell: Cell, use_hyperlink_urls: bool):
    if use_hyperlink_urls:
        value = cell.link or cell.value
    else:
        value = cell.value
    return value


def get_spreadsheet_id_from_url(spreadsheet_url: str) -> str:
    parsed = urlparse(spreadsheet_url)
    if parsed.hostname != "docs.google.com":
        raise GoogleSheetsError(
            f"Spreadsheet URL domain ({parsed.hostname}) should be 'docs.google.com'"
        )

    match = re.fullmatch(r"/spreadsheets/d/(?P<spreadsheet_id>[^/]+)(/.*)?", parsed.path)

    if match is None:
        raise GoogleSheetsError(
            f"Spreadsheet URL ({spreadsheet_url}) does not match expected pattern!"
        )
    return match.group("spreadsheet_id")


def serial_number_format_to_datetime(day_offset: float) -> datetime.datetime:
    """The "serial number" format is the number of days since December 30, 1899.
    Convert a series of floats in "serial number" format to datetime objects.

    See https://developers.google.com/sheets/api/reference/rest/v4/DateTimeRenderOption

    :param day_offset: A floating point number representing the fractional number of days
        since December 30, 1988
    :return: A datetime corresponding to the input day offsets in serial number format
    """
    reference_datetime = datetime.datetime(1899, 12, 30)
    return datetime.timedelta(days=day_offset) + reference_datetime
