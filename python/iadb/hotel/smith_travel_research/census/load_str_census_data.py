"""Load Smith Travel Research hotel Census data into Snowflake."""

import click
import os
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path

from python.iadb.hotel.smith_travel_research.census.configurations import Configurations
from python.iadb.hotel.smith_travel_research.census.data_handling import CensusManager
from python.iadb.load_snowflake import (
    create_and_set_up_new_table,
    create_view,
    drop_old_table,
    swap_tables,
    upload_s3_csv_to_snowflake,
)
from python.iadb.utils import S3Location, get_sonder_snowflake_connection, load_configurations

CONFIGURATION_PATH = Path(__file__).parent / "extract_str_census_data_configurations.yaml"


@click.command()
def main():
    """Load Smith Travel Research hotel Census data into Snowflake.

    The Census data is read from CSV files on S3 and will be loaded into the IA_FORECASTING
    schema.

    The Census data CSV file should be created by the `extract_str_census_data.py` script.
    """
    configuration_dict = load_configurations(configuration_path=CONFIGURATION_PATH)
    configurations = Configurations(**configuration_dict)

    manager = CensusManager.from_configurations(
        bucket_name=os.environ["S3_BUCKET"], configurations=configurations
    )

    sonder_snowflake = get_sonder_snowflake_connection(
        database=os.environ["INVESTMENT_ANALYSIS_DATABASE"]
    )
    census_groups = [tab.census_group for tab in configurations.tabs]
    try:
        for census_group in census_groups:
            _create_and_load_census_table(manager, sonder_snowflake, census_group=census_group)
    finally:
        sonder_snowflake.close()


def _create_and_load_census_table(
    manager: CensusManager, sonder_snowflake: SonderSnowflake, *, census_group: str
) -> None:
    working_table_name = f"updated_smith_travel_research_census_{census_group}"
    final_table_name = f"smith_travel_research_census_{census_group}"
    create_and_set_up_new_table(
        sonder_snowflake,
        table_name=working_table_name,
        create_table_query_name=f"create smith travel research census {census_group} table",
    )
    try:
        for s3_key in manager.discover_extracted_files(census_group):
            location = S3Location(bucket=os.environ["S3_BUCKET"], key=s3_key)
            upload_s3_csv_to_snowflake(sonder_snowflake, location, table_name=working_table_name)
        swap_tables(
            sonder_snowflake,
            source_table_name=working_table_name,
            destination_table_name=final_table_name,
        )
        create_view(
            sonder_snowflake,
            create_view_query_name=f"create smith travel research census {census_group} view",
        )
    finally:
        drop_old_table(sonder_snowflake, table_name=working_table_name)


if __name__ == "__main__":
    main()
