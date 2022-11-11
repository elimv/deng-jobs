import click
import datetime
import dateutil.parser
import googleapiclient.errors
import logging
import os
import snowflake
import sqlalchemy.exc
import time
import uuid
from dengbase.datadog_hook import DatadogHook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from typing import Any, Dict, Iterable, Type

from python.iadb import utils
from python.underwriting import queries as underwriting_queries
from python.underwriting.deal import Deal
from python.underwriting.errors import (
    DataCellCleaningError,
    DataValidationError,
    UnderwritingSheetIsMissingTab,
)
from python.underwriting.google_drive import GoogleDriveFileLister
from python.underwriting.google_sheets import (
    CellContainsAnError,
    CouldNotAccessSheetError,
    GoogleSheets,
    GoogleSheetsError,
    get_spreadsheet_id_from_url,
)
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import (
    get_all_underwriting_data_type_names,
    get_underwriting_data_type_by_name,
)

logger.setLevel(logging.INFO)
underwriting_data_type_names = get_all_underwriting_data_type_names()


@click.command()
@click.option(
    "--underwriting-data",
    "underwriting_data_type_name",
    type=click.Choice(underwriting_data_type_names),
    required=True,
    help=(
        f"Name of the underwriting data to be extracted from google sheets. "
        f"Valid choices are: {underwriting_data_type_names!r}"
    ),
)
@click.option(
    "--drive-id",
    "google_drive_id",
    type=str,
    required=True,
    help="ID of the shared Google drive containing the Underwriting spreadsheets from which to "
    "extract data.",
)
def main(underwriting_data_type_name: str, google_drive_id: str):
    underwriting_data_type = get_underwriting_data_type_by_name(underwriting_data_type_name)

    current_timestamp_ms = int(time.time()) * 1000
    tomorrow_timestamp_ms = current_timestamp_ms + 24 * 60 * 60 * 1000

    logger.info(f"Session ID: {get_session_id()}")
    logger.info(
        f"Datadog events: "
        f"https://app.datadoghq.com/event/stream?query=tags%3Asession%3A{get_session_id()}"
        f"%2Cdomain%3Aunderwriting"
        f"%2Cexported-data%3A{underwriting_data_type.__name__.lower()}"
        f"&from_ts={current_timestamp_ms}"
        f"&to_ts={tomorrow_timestamp_ms}"
    )

    sonder_snowflake = utils.get_sonder_snowflake_connection()
    google_sheets_reader = GoogleSheets(
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT"
    )
    google_drive_file_lister = GoogleDriveFileLister(
        drive_id=google_drive_id,
        sort_order="modifiedTime",
        fields=["id", "modifiedTime"],
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT",
    )

    table_name = underwriting_data_type.snowflake_table_name
    table_schema = get_table_schema(table_name)

    create_table(sonder_snowflake, underwriting_data_type)
    underwriting_deals = get_underwriting_deals_from_snowflake(
        sonder_snowflake,
        google_sheets_reader=google_sheets_reader,
        google_drive_file_lister=google_drive_file_lister,
        table_name=table_name,
        underwriting_data_type=underwriting_data_type,
    )
    for deal in underwriting_deals:
        deal.save_data_csv_to_s3()
        try:
            deal.load_data_to_snowflake(sonder_snowflake, table_schema=table_schema)
        except (snowflake.connector.ProgrammingError, sqlalchemy.exc.ProgrammingError) as exc:
            error_message = str(exc.args[0])
            message = (
                f"Could not load deal data to Snowflake ({deal}). "
                f"Error message: {error_message}"
            )
            _handle_underwriting_extraction_error(
                message,
                underwriting_data_type,
                deal_info={"link_to_underwriting": deal.url, "deal_id": deal.deal_id},
            )


def get_table_schema(table_name: str) -> Dict[str, str]:
    table_schema = {
        "database": os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        "schema": "IA_FORECASTING",
        "tablename": table_name,
    }
    return table_schema


def create_table(
    sonder_snowflake: SonderSnowflake, underwriting_data_type: Type[BaseUnderwritingData]
) -> None:
    full_table_name = resolve_full_table_name(underwriting_data_type.snowflake_table_name)
    sonder_snowflake.execute(underwriting_data_type.create_table_sql, full_table_name)


def resolve_full_table_name(table_name: str) -> str:
    table_schema = get_table_schema(table_name=table_name)
    return f"{table_schema['database']}.{table_schema['schema']}.{table_schema['tablename']}"


def _get_file_modification_times_from_google_drive(
    google_drive_file_lister: GoogleDriveFileLister,
) -> Dict[str, datetime.datetime]:
    file_modification_times = {}
    for drive_file in google_drive_file_lister.files():
        modification_time = dateutil.parser.parse(drive_file["modifiedTime"])
        modification_time.astimezone(datetime.timezone.utc)
        modification_time_utc = modification_time.replace(tzinfo=None)
        file_modification_times[drive_file["id"]] = modification_time_utc
    return file_modification_times


def should_be_updated(
    deal_info: Dict[str, Any], drive_modification_times: Dict[str, datetime.datetime]
) -> bool:
    sheet_id = get_spreadsheet_id_from_url(deal_info["link_to_underwriting"])

    sheet_not_readable_in_shared_drive = sheet_id not in drive_modification_times
    if sheet_not_readable_in_shared_drive:
        logger.info(
            f"Deal ({deal_info['deal_id']}) does not have a modification time "
            f"(Perhaps no read permission)"
        )
        return False

    extracted_datetime = deal_info["most_recent_sheet_extraction_datetime"]
    has_not_yet_been_extracted = extracted_datetime is None
    if has_not_yet_been_extracted:
        logger.info(f"Deal ({deal_info['deal_id']}) has no previous extraction")
        return True

    sheet_update_datetime = drive_modification_times[sheet_id]
    update_datetime_of_last_extraction = deal_info["most_recent_sheet_updated_datetime"]
    sheet_updated_since_last_extraction = sheet_update_datetime > update_datetime_of_last_extraction
    if sheet_updated_since_last_extraction:
        logger.info(f"Deal ({deal_info['deal_id']} has been updated since last extraction")
        return True

    previously_extracted_id = get_spreadsheet_id_from_url(
        deal_info["most_recent_underwriting_sheet_url"]
    )
    sheet_is_different_since_last_extraction = sheet_id != previously_extracted_id
    if sheet_is_different_since_last_extraction:
        logger.info(f"Deal ({deal_info['deal_id']} has a different sheet since last extraction")
        return True

    return False


def get_underwriting_deals_from_snowflake(
    sonder_snowflake: SonderSnowflake,
    google_sheets_reader: GoogleSheets,
    google_drive_file_lister: GoogleDriveFileLister,
    table_name: str,
    underwriting_data_type: Type[BaseUnderwritingData],
) -> Iterable[Deal]:

    rows = _get_deals_from_snowflake(sonder_snowflake, table_name)
    drive_modification_times = _get_file_modification_times_from_google_drive(
        google_drive_file_lister
    )

    for deal_info in rows:
        logger.info(f"Working on deal: ID={deal_info['deal_id']}")
        if not should_be_updated(deal_info, drive_modification_times):
            logger.info(f"Deal ({deal_info['deal_id']}) should not be update. Skipping...")
            continue
        try:
            sheet_id = get_spreadsheet_id_from_url(deal_info["link_to_underwriting"])
            deal = Deal(
                deal_id=deal_info["deal_id"],
                url=deal_info["link_to_underwriting"],
                google_sheets_reader=google_sheets_reader,
                underwriting_data_type=underwriting_data_type,
                last_updated_datetime=drive_modification_times[sheet_id],
            )
        except CellContainsAnError as exc:
            message = (
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"contains a cell with an error: {exc}"
            )

            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )

            time.sleep(2)  # To avoid being throttled by the Google API (max rate 60 reqs / 60 s)
        except UnderwritingSheetIsMissingTab as exc:
            message = (
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"doesn't have a tab named {exc.tab_name}"
            )
            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )

            time.sleep(2)  # To avoid being throttled by the Google API (max rate 60 reqs / 60 s)
        except CouldNotAccessSheetError as exc:
            message = (
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"could not be read: {exc}"
            )
            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )

            time.sleep(2)  # To avoid being throttled by the Google API (max rate 60 reqs / 60 s)
        except DataCellCleaningError as exc:
            message = (
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"contains an invalid value in field '{exc.field}': {exc.value} "
                f"(type={type(exc.value)}): {exc}"
            )
            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )
        except DataValidationError as exc:
            message = (
                f"The cells data in Underwriting model {deal_info['link_to_underwriting']} "
                f"is not valid: {exc}"
            )
            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )
        except googleapiclient.errors.HttpError as exc:
            message = f"Could not access google API: {str(exc)}"
            _handle_underwriting_extraction_error(
                message, underwriting_data_type, deal_info=deal_info
            )
        else:
            yield deal


def _get_deals_from_snowflake(sonder_snowflake, table_name):
    full_table_name = resolve_full_table_name(table_name=table_name)
    rows = sonder_snowflake.ret_query(
        underwriting_queries.UNDERWRITING_DEALS_SQL,
        params=(full_table_name,),
        column_name_tolower=True,
    )
    return rows


@lru_cache()
def get_session_id() -> str:
    return str(uuid.uuid4())


def _handle_underwriting_extraction_error(
    message: str, underwriting_data_type: Type[BaseUnderwritingData], deal_info: Dict[str, Any]
):
    try:
        spreadsheet_id = get_spreadsheet_id_from_url(deal_info["link_to_underwriting"])
    except GoogleSheetsError:
        spreadsheet_id = "error-parsing-spreadsheet-url"
    datadog_hook = DatadogHook(
        api_key=os.environ["DATA_ENG_DATADOG_API_KEY"],
        app_key=os.environ["DATA_ENG_DATADOG_APP_KEY"],
    )
    datadog_hook.send_event(
        title="Error extracting Underwriting Data",
        description=message,
        tags=[
            "team:data-eng",
            "domain:underwriting",
            f"exported-data:{underwriting_data_type.__name__.lower()}",
            f"session:{get_session_id()}",
            f"spreadsheet-id:{spreadsheet_id}",
            f"deal-id:{deal_info['deal_id']}",
        ],
    )
    logger.warning(message)


if __name__ == "__main__":
    main()
