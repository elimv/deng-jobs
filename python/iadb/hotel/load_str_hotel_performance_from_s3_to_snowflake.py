import click
import os
from typing import Iterable

from python.iadb.constants import Constants
from python.iadb.load_snowflake import (
    create_and_set_up_new_table,
    create_view,
    drop_old_table,
    swap_tables,
    upload_s3_csv_to_snowflake,
)
from python.iadb.utils import S3Location, get_sonder_snowflake_connection


def get_sources() -> Iterable[S3Location]:
    """Get the location of the source files from S3 (i.e. the augmented data)
    Each source is a CSV file of hotel performance augmented with third-party data.
    """

    str_hotel_performance_data_source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.str_hotel_performance_augmented_with_features_s3_key,
    )
    return [str_hotel_performance_data_source]


@click.command()
def main():
    sonder_snowflake = get_sonder_snowflake_connection()
    working_table_name = "updated_hotel_forecasting"
    final_table_name = "hotel_forecasting"
    try:
        create_and_set_up_new_table(
            sonder_snowflake,
            table_name=working_table_name,
            create_table_query_name="create hotel forecasting table",
        )
        for source in get_sources():
            upload_s3_csv_to_snowflake(sonder_snowflake, source, table_name=working_table_name)
        swap_tables(
            sonder_snowflake,
            source_table_name=working_table_name,
            destination_table_name=final_table_name,
        )
        create_view(sonder_snowflake, create_view_query_name="create hotel performance view")
    finally:
        drop_old_table(sonder_snowflake, table_name=working_table_name)
        sonder_snowflake.close()


if __name__ == "__main__":
    main()
