import click
import logging
import os
import snowflake
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Iterable

from python.iadb import utils
from python.underwriting.forecasted_monthly_cashflows import queries as underwriting_queries
from python.underwriting.forecasted_monthly_cashflows.deal import Deal
from python.underwriting.forecasted_monthly_cashflows.errors import UnderwritingSheetIsMissingTab

logger.setLevel(logging.INFO)


@click.command()
def main():
    sonder_snowflake = utils.get_sonder_snowflake_connection()

    table_schema = {
        "database": os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        "schema": "IA_FORECASTING",
        "tablename": "FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN",
    }

    create_table(sonder_snowflake, table_schema=table_schema)
    underwriting_deals = get_underwriting_urls_from_snowflake(sonder_snowflake)
    for deal in underwriting_deals:
        if not deal.should_be_updated():
            logger.info(f"Deal ({deal}) is already up to date. Skipping...")
            continue

        deal.save_cashflows_csv_to_s3()
        try:
            deal.load_cashflows_to_snowflake(sonder_snowflake, table_schema=table_schema)
        except snowflake.connector.ProgrammingError:
            logger.warning(f"Could not load deal data to Snowflake ({deal})")


def create_table(sonder_snowflake: SonderSnowflake, table_schema):
    full_table_name = (
        f"{table_schema['database']}.{table_schema['schema']}.{table_schema['tablename']}"
    )
    sonder_snowflake.execute(underwriting_queries.CREATE_TABLE_SQL, full_table_name)


def get_underwriting_urls_from_snowflake(sonder_snowflake: SonderSnowflake) -> Iterable[Deal]:
    rows = sonder_snowflake.ret_query(underwriting_queries.UNDERWRITING_DEALS_SQL)

    for row in rows:
        # Convert keys to lowercase
        deal_info = {key.lower(): value for key, value in row.items()}

        logger.info(f"Working on deal: ID={deal_info['deal_id']}")
        try:
            extracted_datetime = deal_info["most_recent_sheet_extraction_datetime"]
            sheet_updated_datetime = deal_info["most_recent_sheet_updated_datetime"]

            deal = Deal(
                deal_id=deal_info["deal_id"],
                url=deal_info["link_to_underwriting"],
                most_recent_sheet_extraction_datetime=extracted_datetime,
                most_recent_sheet_updated_datetime=sheet_updated_datetime,
            )
        except UnderwritingSheetIsMissingTab as exc:
            logger.warning(
                f"The Underwriting model {deal_info['link_to_underwriting']} "
                f"doesn't have a tab named {exc.tab_name}. Skipping..."
            )
        else:
            yield deal


if __name__ == "__main__":
    main()
