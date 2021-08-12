import click
import googleapiclient.errors
import logging
import os
import snowflake
import time
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Dict, Iterable, Type

from python.iadb import utils
from python.underwriting import queries as underwriting_queries
from python.underwriting.deal import Deal
from python.underwriting.errors import DataCellCleaningError, UnderwritingSheetIsMissingTab
from python.underwriting.google_sheets import CellContainsAnError, GoogleSheets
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
def main(underwriting_data_type_name: str):
    sonder_snowflake = utils.get_sonder_snowflake_connection()
    google_sheets_reader = GoogleSheets(
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT"
    )

    underwriting_data_type = get_underwriting_data_type_by_name(underwriting_data_type_name)

    table_name = underwriting_data_type.snowflake_table_name
    table_schema = get_table_schema(table_name)

    create_table(sonder_snowflake, underwriting_data_type)
    underwriting_deals = get_underwriting_deals_from_snowflake(
        sonder_snowflake,
        google_sheets_reader=google_sheets_reader,
        table_name=table_name,
        underwriting_data_type=underwriting_data_type,
    )
    for deal in underwriting_deals:
        if not deal.should_be_updated():
            logger.info(f"Deal ({deal}) is already up to date. Skipping...")
            continue

        deal.save_data_csv_to_s3()
        try:
            deal.load_data_csv_from_s3_to_snowflake(sonder_snowflake, table_schema=table_schema)
        except snowflake.connector.ProgrammingError:
            logger.warning(f"Could not load deal data to Snowflake ({deal})")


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


def get_underwriting_deals_from_snowflake(
    sonder_snowflake: SonderSnowflake,
    google_sheets_reader: GoogleSheets,
    table_name: str,
    underwriting_data_type: Type[BaseUnderwritingData],
) -> Iterable[Deal]:
    full_table_name = resolve_full_table_name(table_name=table_name)

    rows = sonder_snowflake.ret_query(
        underwriting_queries.UNDERWRITING_DEALS_SQL,
        params=(full_table_name,),
        column_name_tolower=True,
    )

    for deal_info in rows:
        logger.info(f"Working on deal: ID={deal_info['deal_id']}")
        try:
            extracted_datetime = deal_info["most_recent_sheet_extraction_datetime"]
            sheet_updated_datetime = deal_info["most_recent_sheet_updated_datetime"]
            previously_extracted_url = deal_info["most_recent_underwriting_sheet_url"]

            deal = Deal(
                deal_id=deal_info["deal_id"],
                url=deal_info["link_to_underwriting"],
                most_recent_sheet_extraction_datetime=extracted_datetime,
                most_recent_sheet_updated_datetime=sheet_updated_datetime,
                most_recent_underwriting_sheet_url=previously_extracted_url,
                google_sheets_reader=google_sheets_reader,
                underwriting_data_type=underwriting_data_type,
            )
        except CellContainsAnError as exc:
            logger.warning(
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"contains a cell with an error: {exc}. Skipping..."
            )
            time.sleep(2)  # To avoid being throttled by the Google API (max rate 60 reqs / 60 s)
        except UnderwritingSheetIsMissingTab as exc:
            logger.warning(
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"doesn't have a tab named {exc.tab_name}. Skipping..."
            )
            time.sleep(2)  # To avoid being throttled by the Google API (max rate 60 reqs / 60 s)
        except DataCellCleaningError as exc:
            logger.warning(
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"contains an invalid value in field '{exc.field}': {exc.value} "
                f"(type={type(exc.value)})"
            )
        except googleapiclient.errors.HttpError as exc:
            logger.warning(f"Could not access google API: {str(exc)}")
        else:
            yield deal


if __name__ == "__main__":
    main()
