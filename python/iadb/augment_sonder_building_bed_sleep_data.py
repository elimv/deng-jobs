import click
import os
import pandas as pd
import yaml
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, List

from python.iadb import queries
from python.iadb.constants import Constants
from python.iadb.utils import (
    S3Location,
    get_current_utc_datetime,
    get_sonder_snowflake_connection,
    pull_from_s3,
    push_to_s3,
)

CONFIGURATION_PATH = (
    Path(__file__).parent / "augment_sonder_building_bed_sleep_data_configurations.yaml"
)


def get_source() -> S3Location:
    """Get the location of the source file from S3 (i.e. the data to augment)
    The source is a CSV file of performance of Sonder units aggregated
    to the building-bed-sleep-level.
    """
    source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_building_aggregation_s3_key,
    )
    return source


def get_destination() -> S3Location:
    """Get the location of the destination file from S3 (i.e. the augmented data)
    The destination is a CSV file of Sonder building-bed-sleep-level performance
    augmented with third-party data and other building features.
    """
    dest = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_buildings_augmented_with_features_s3_key,
    )
    return dest


def get_building_dataframe_from_s3(source: S3Location) -> pd.DataFrame:
    """Pull CSV data from S3 and convert columns appropriately.

    :param source: S3 location (bucket and key) of the source file
    :return: A pandas dataframe
    """
    logger.info("Reading remote data file from S3: bucket=%s; key=%s", source.bucket, source.key)
    building_df = pull_from_s3(source)

    building_df["report_date"] = pd.to_datetime(building_df["report_date"])
    return building_df


def get_dataframe_from_file(input_filename: str) -> pd.DataFrame:
    """Read CSV data from file and convert columns appropriately.

    :param input_filename: Path to the CSV file to read
    :return: A pandas dataframe
    """
    logger.info("Reading local data file: %s", input_filename)
    building_df = pd.read_csv(input_filename, parse_dates=["report_date"])
    return building_df


def get_dataframe_from_database(sonder_snowflake: SonderSnowflake, query_name: str) -> pd.DataFrame:
    """Query snowflake database and construct a dataframe from the results

    :param sonder_snowflake: An active SonderSnowflake DB connection
    :param query_name: The name of the query to use
    :return: A pandas dataframe of the query results
        (Note: column names are converted to lower case)
    """
    logger.info("Getting data with query '%s", query_name)
    query = queries.get_query(query_name)
    df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return df


def _validate_no_duplicates(series: pd.Series) -> None:
    """Validate that there are no duplicates. If there is a duplicate raise an error.

    :param series: Pandas Series to check for duplicates
    """
    number_of_duplicates = series.duplicated(keep="first").sum()
    if number_of_duplicates:
        raise ValueError(
            f"Series contains duplicate values (number of duplicates: {number_of_duplicates})"
        )


def extract_columns(
    building_df: pd.DataFrame,
    additional_data: pd.DataFrame,
    *,
    columns_to_include: List[str],
    join_on: str,
) -> pd.DataFrame:
    """Given a dataframe, extract columns of interest and ensure they're
        aligned with the `building_df` dataframe.

    :param building_df: Pandas dataframe to align to
    :param additional_data: A pandas dataframe containing columns to extract and align
    :param columns_to_include: The names of the columns in `additional_data`
        that should be extracted
    :param join_on: The name of the column in both `additional_data` and
        `building_df` that should be use for alignment
    :return: A pandas dataframe containing `columns_to_include` aligned to `building_df`
    """
    logger.info("Extracting %d columns; Aligning on %s", len(columns_to_include), join_on)
    logger.debug("Columns to include: %s", columns_to_include)

    _validate_no_duplicates(additional_data[join_on])

    # Clean up additional_data
    to_merge = additional_data.dropna(how="all", subset=columns_to_include)
    to_merge = to_merge.drop_duplicates(subset=[join_on])

    # Extract relevant columns for each building ID
    merged = building_df[[join_on]].merge(to_merge, how="left", on=join_on)
    extracted_columns_df = merged[columns_to_include]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    extracted_columns_df.index = building_df.index
    return extracted_columns_df


def _load_configurations() -> Dict[str, Any]:
    """Load configurations that specify what additional data sources should be
    used to augment the data, as well as how to clean and output the data
    """
    logger.info("Loading configurations: %s", CONFIGURATION_PATH)
    with open(CONFIGURATION_PATH, "r") as ff:
        configurations = yaml.safe_load(ff)
    return configurations["configurations"]


@click.command()
@click.option(
    "--input-filename",
    default=None,
    type=click.Path(readable=True, dir_okay=False),
    help="Read sonder unit performance from CSV file locally with the specified file name. "
    "Note: Doing this will automatically set the `--no-s3` flag. "
    "(Default: read CSV file from S3)",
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
def main(input_filename: str, save_filename: str, upload_csv_to_s3: bool):
    if input_filename:
        building_df = get_dataframe_from_file(input_filename)
        if upload_csv_to_s3:
            logger.warning("Disabling results upload to S3 because input file is local!")
        upload_csv_to_s3 = False
    else:
        source = get_source()
        building_df = get_building_dataframe_from_s3(source)

    configurations = _load_configurations()
    augmented_df = _augment_building_data(building_df, configurations)

    if save_filename is not None:
        logger.info("Writing output datafile locally: %s", save_filename)
        augmented_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push aggregated building performance data to S3
        destination = get_destination()
        logger.info(
            "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
        )
        push_to_s3(augmented_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


def _augment_building_data(
    building_df: pd.DataFrame, configurations: Dict[str, Any]
) -> pd.DataFrame:
    """Given a pandas dataframe of Sonder building information, augment it with
        additional data, as specified in the configurations provided.

    :param building_df: A pandas dataframe of data at the building-bed-sleep-level
    :param configurations: Configurations specifying what data should be used to
        augment the input data and how to present the output data
    :return: An augmented, cleaned pandas dataframe
    """
    augmented_df = building_df.copy()

    sonder_snowflake = get_sonder_snowflake_connection()
    try:
        for additional_data_source in configurations["additional_data_sources"]:
            logger.info("Augmenting with '%s' data", additional_data_source["name"])
            additional_data = get_dataframe_from_database(
                sonder_snowflake=sonder_snowflake, query_name=additional_data_source["query_name"]
            )
            columns = extract_columns(
                augmented_df,
                additional_data,
                columns_to_include=additional_data_source["columns_to_include"],
                join_on=additional_data_source["join_on"],
            )
            augmented_df = augmented_df.join(columns)
    finally:
        sonder_snowflake.close()

    # Create market column from city-to-market mapping
    augmented_df["market"] = get_market_names(augmented_df, configurations["market_mapping"])

    # Create created-on column
    augmented_df["createdon"] = get_current_utc_datetime()

    # Clean up dataframe
    augmented_df = augmented_df[configurations["output_columns"]]

    return augmented_df


def get_market_names(augmented_df: pd.DataFrame, market_mapping: Dict[str, str]) -> pd.Series:
    markets = augmented_df["city"].map(market_mapping)
    is_missing = markets.isnull()
    cities_missing_from_mapping = augmented_df.loc[is_missing, "city"].unique().tolist()

    num_missing = is_missing.sum()
    if num_missing:
        raise ValueError(
            f"Found {num_missing} rows with missing markets! "
            f"(Missing markets: {cities_missing_from_mapping})\n"
            f"Ensure `market_mapping` is complete. "
            f"`market_mapping` should contain a mapping of all possible `city` names, each mapped "
            f"to their corresponding `market` name."
        )
    return markets.rename("market")


if __name__ == "__main__":
    main()
