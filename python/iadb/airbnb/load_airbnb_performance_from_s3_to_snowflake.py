import click
import os
from typing import Any, Dict, Iterable

from python.iadb.airbnb import (
    get_augmented_airbnb_performance_manifest_location,
    get_augmented_city_data_location,
    read_json_from_s3,
)
from python.iadb.constants import Constants
from python.iadb.load_snowflake import (
    create_and_set_up_new_table,
    create_view,
    drop_old_table,
    swap_tables,
    upload_s3_csv_to_snowflake,
)
from python.iadb.utils import S3Location, get_sonder_snowflake_connection


def get_source() -> S3Location:
    """Get the location of the source file from S3 (i.e. the augmented data)
    The source is a CSV file of Sonder building-bed-sleep-level performance
    augmented with third-party data and other building features.
    """
    source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_buildings_augmented_with_features_s3_key,
    )
    return source


def read_manifest() -> Dict[str, Any]:
    results_manifest_location = get_augmented_airbnb_performance_manifest_location()
    results_manifest = read_json_from_s3(results_manifest_location)
    return results_manifest


def get_augmented_airbnb_city_performance_data_locations(
    results_manifest: Dict[str, Any],
) -> Iterable[S3Location]:
    for info in results_manifest["city_results"]:
        yield get_augmented_city_data_location(info["city"], results_manifest["job_run"])


@click.command()
def main():
    results_manifest = read_manifest()
    sources = get_augmented_airbnb_city_performance_data_locations(results_manifest)

    sonder_snowflake = get_sonder_snowflake_connection()
    working_table_name = "updated_airbnb_forecasting"
    final_table_name = "airbnb_forecasting"
    try:
        create_and_set_up_new_table(
            sonder_snowflake,
            table_name=working_table_name,
            create_table_query_name="create airbnb forecasting table",
        )
        for source in sources:
            upload_s3_csv_to_snowflake(sonder_snowflake, source, table_name=working_table_name)
        swap_tables(
            sonder_snowflake,
            source_table_name=working_table_name,
            destination_table_name=final_table_name,
        )
        create_view(sonder_snowflake, create_view_query_name="create airbnb performance view")
    finally:
        drop_old_table(sonder_snowflake, table_name=working_table_name)
        sonder_snowflake.close()


if __name__ == "__main__":
    main()
