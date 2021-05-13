import datetime
import googleapiclient.errors
import pandas as pd
import pygsheets
from dengbase.logger import logger
from typing import NamedTuple

REQUIRED_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


class GoogleSheetsData(NamedTuple):
    dataframe: pd.DataFrame
    last_updated_datetime: datetime.datetime


class GoogleSheetsError(Exception):
    pass


class GoogleSheets:
    def __init__(self):
        self.client = pygsheets.authorize(
            service_account_env_var="SERVICE_ACCOUNT_ENV_VAR", scopes=REQUIRED_SCOPES
        )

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
        return GoogleSheetsData(dataframe=df, last_updated_datetime=sheet.updated)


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
