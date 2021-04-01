"""Extract and format Smith Travel Research hotel Census data."""

import click
import os
from dengbase.logger import logger
from pathlib import Path

from python.iadb.hotel.smith_travel_research.census.configurations import Configurations
from python.iadb.hotel.smith_travel_research.census.data_handling import CensusData, CensusManager
from python.iadb.utils import load_configurations

CONFIGURATION_PATH = Path(__file__).parent / "extract_str_census_data_configurations.yaml"


@click.command()
def main():
    """Extract and format Smith Travel Research hotel Census data.

    Excel (.xlsx) data files provided by STR should be loaded into S3. They are read
    from S3, data are extracted according to the configurations file, and the formatted
    data are loaded as CSV files back to S3.

    The data in the CSV files are eventually loaded into Snowflake with the
    `load_str_census_data.py` script.
    """
    configuration_dict = load_configurations(configuration_path=CONFIGURATION_PATH)
    configurations = Configurations(**configuration_dict)

    manager = CensusManager.from_configurations(
        bucket_name=os.environ["S3_BUCKET"], configurations=configurations
    )

    for s3_key in manager.discover_new_files():
        logger.info(f"Working on {s3_key}")

        filename = s3_key.split("/")[-1]

        _extract_file(filename, manager, configurations)
        manager.mark_file_as_done(filename)


def _extract_file(file_name: str, manager: CensusManager, configurations: Configurations) -> None:
    for tab in configurations.tabs:
        logger.info(f"Extracting tab '{tab.name}'")
        census_data = CensusData(file_name=file_name, tab=tab)
        manager.read_from_s3(census_data)
        census_data.format_data()
        manager.write_to_s3(census_data)


if __name__ == "__main__":
    main()
