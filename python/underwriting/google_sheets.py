import datetime
import dateutil.parser
import googleapiclient.errors
import json
import os
import pandas as pd
import pygsheets
from dengbase.logger import logger
from google.oauth2 import service_account
from googleapiclient.discovery import build
from typing import NamedTuple

REQUIRED_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


class GoogleSheetsData(NamedTuple):
    dataframe: pd.DataFrame
    last_updated_datetime_utc: datetime.datetime


class GoogleSheetsError(Exception):
    pass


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

    def read_sheet_as_dataframe(
        self, spreadsheet_url: str, worksheet_tab_name: str
    ) -> GoogleSheetsData:
        logger.info(
            f"Reading Google Sheet (URL={spreadsheet_url}, worksheet_tab_name={worksheet_tab_name}"
        )
        try:
            sheet = self.client.open_by_url(spreadsheet_url)
            worksheet = sheet.worksheet_by_title(worksheet_tab_name)
        except pygsheets.exceptions.WorksheetNotFound:
            logger.warning(f"Could not find worksheet called '{worksheet_tab_name}'!")
            raise GoogleSheetsError(f"Could not find worksheet called '{worksheet_tab_name}'!")
        except googleapiclient.errors.HttpError:
            logger.warning(f"Could not access Google sheet ({spreadsheet_url})")
            raise GoogleSheetsError(f"Could not access Google sheet ({spreadsheet_url})")

        # We must set numerize=False because the Google Sheets API already returns unformatted
        # values (i.e. numbers) instead of formatted strings and if we re-numerize, pygsheets
        # will inadvertently convert floats to integers!
        df = worksheet.get_as_df(
            value_render=pygsheets.ValueRenderOption["UNFORMATTED_VALUE"], numerize=False
        )
        last_updated_datetime = self.get_updated_datetime(sheet.id)
        last_updated_datetime.astimezone(datetime.timezone.utc)
        last_updated_datetime_utc = last_updated_datetime.replace(tzinfo=None)

        return GoogleSheetsData(dataframe=df, last_updated_datetime_utc=last_updated_datetime_utc)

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


def serial_number_format_to_datetime(day_offsets: pd.Series) -> pd.Series:
    """The "serial number" format is the number of days since December 30, 1899.
    Convert a series of floats in "serial number" format to datetime objects.

    See https://developers.google.com/sheets/api/reference/rest/v4/DateTimeRenderOption

    :param day_offsets: A series of floats representing the fractional number of days
        since December 30, 1988
    :return: A series of datetimes corresponding to the input day offsets in
        serial number format
    """
    return pd.to_timedelta(day_offsets, unit="days") + pd.to_datetime("1899-12-30")
