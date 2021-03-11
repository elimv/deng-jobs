import click
import logging
import os
import pandas as pd
from dengbase.logger import logger
from pathlib import Path
from typing import Any, Dict, List, Optional

from python.iadb import utils
from python.iadb.augment import augment_dataframe
from python.iadb.constants import Constants
from python.iadb.data_loader import load_dataframe
from python.iadb.utils import (
    get_current_utc_datetime,
    get_sonder_snowflake_connection,
    load_configurations,
)

CONFIGURATION_PATH = Path(__file__).parent / "augment_str_hotel_data_configurations.yaml"


logger.setLevel(logging.DEBUG)


def augment_hotel_data(hotels_df: pd.DataFrame, configurations: Dict[str, Any]) -> pd.DataFrame:
    sonder_snowflake = get_sonder_snowflake_connection()
    try:
        augmented_df = augment_dataframe(
            hotels_df,
            configurations,
            sonder_snowflake,
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        )
    finally:
        sonder_snowflake.close()

    # Create created-on column
    augmented_df["createdon"] = get_current_utc_datetime()

    # Clean up dataframe
    augmented_df = augmented_df[configurations["output_columns"]]
    return augmented_df


@click.command()
@click.option(
    "--local-filename",
    "local_filenames",
    default=None,
    multiple=True,
    type=click.Path(readable=True, dir_okay=False),
    help="Read CSV file of trailing twelve month hotel performance from the provided path. "
    "Note: Doing this will automatically set the `--no-s3` flag. "
    "(Default: read data from S3)",
)
@click.option(
    "--save-filename",
    default=None,
    type=click.Path(writable=True, dir_okay=False),
    help="Save resulting CSV file locally with the specified file name "
    "(Default: don't save locally)",
)
@click.option(
    "--no-s3",
    "upload_csv_to_s3",
    is_flag=True,
    default=True,
    help="Do not push the resulting CSV file to S3 (Default: push to S3)",
)
def main(
    local_filenames: Optional[List[str]],
    save_filename: str,
    upload_csv_to_s3: bool,
):
    if local_filenames and upload_csv_to_s3:
        logger.warning("Disabling results upload to S3 because input files are local!")
        upload_csv_to_s3 = False

    configurations = load_configurations(CONFIGURATION_PATH)

    hotels_df = read_hotel_performance_dataframe(local_filenames, configurations)
    augmented_df = augment_hotel_data(hotels_df, configurations)

    output_results(augmented_df, save_filename, upload_csv_to_s3)


def read_hotel_performance_dataframe(
    local_input_paths: Optional[List[str]], configurations: Dict[str, Any]
) -> pd.DataFrame:
    columns_to_use = configurations.get("input_columns", None)

    locations = local_input_paths or get_sources()

    dataframes = []
    for location in locations:
        dataframes.append(load_dataframe(location, columns_to_use=columns_to_use))

    properties_df = pd.concat(dataframes, ignore_index=True)
    properties_df["hotel_id"] = properties_df["hotel_id"].astype("str")

    return properties_df


def output_results(
    hotel_performance: pd.DataFrame, save_filename: str, upload_csv_to_s3: bool
) -> None:
    if save_filename is not None:
        save_results_to_disk(hotel_performance, save_filename)

    if upload_csv_to_s3:
        upload_results_to_s3(hotel_performance)
    else:
        logger.warning("Skipping writing results to S3!")


def save_results_to_disk(hotel_performance, save_filename):
    logger.info("Writing output datafile locally: %s", save_filename)
    hotel_performance.to_csv(save_filename, index=False)


def upload_results_to_s3(hotel_performance):
    # Push prepared unit performance data to S3
    destination = get_destination()
    logger.info(
        "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
    )
    utils.push_to_s3(hotel_performance, destination)


def get_sources() -> List[utils.S3Location]:
    """Get the location of the source file in S3
    The source is a CSV file of trailing twelve month hotel performance.
    """
    smith_travel_research_source = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.str_hotel_performance_results_s3_key,
    )
    kalibri_source = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.kalibri_hotel_performance_results_s3_key,
    )
    return [smith_travel_research_source, kalibri_source]


def get_destination() -> utils.S3Location:
    """Get the location of the destination file in S3
    The destination is a CSV file of trailing twelve month hotel performance
    augmented with 3rd party data
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.str_hotel_performance_augmented_with_features_s3_key,
    )
    return dest


if __name__ == "__main__":
    main()
