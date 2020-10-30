import click
import os
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake

from python.iadb import queries
from python.iadb.constants import Constants
from python.iadb.utils import S3Location, get_sonder_snowflake_connection, pull_from_s3, push_to_s3

OUTPUT_COLUMNS = [
    "building_bed_sleep_id",
    "market",
    "address",
    "trulia_neighborhood",
    "trulia_neighborhood_id",
    "city",
    "latitude",
    "longitude",
    "number_of_units",
    "bedrooms",
    "sleeps",
    "first_unit_live_date",
    "latest_unit_live_date",
    "first_unit_approx_dead_date",
    "latest_unit_approx_dead_date",
    "pool",
    "gym",
    "outdoor_space",
    "report_date",
    "ttm_revenue",
    "ttm_bookable_days",
    "ttm_booked_days",
    "ttm_occupancy",
    "ttm_revpar",
    "ttm_adjusted_revpar",
    "number_of_reviews",
    "rating_overall",
    "rating_communication",
    "rating_accuracy",
    "rating_cleanliness",
    "rating_checkin",
    "rating_location",
    "walk_score",
    "transit_score",
    "bike_score",
]

CITY_TO_MARKET = {
    "Alexandria": "Washington",
    "Atlanta": "Atlanta",
    "Austin": "Austin",
    "Boston": "Boston",
    "Brookline": "Boston",
    "Chicago": "Chicago",
    "Dallas": "Dallas",
    "Denver": "Denver",
    "Detroit": "Detroit",
    "Dubai": "Dubai",
    "Dublin": "Dublin",
    "Houston": "Houston",
    "London": "London",
    "Miami": "Miami",
    "Miami Beach": "Miami",
    "Minneapolis": "Minneapolis",
    "Montreal": "Montreal",
    "Montréal": "Montreal",
    "Mountain View": "San Francisco",
    "Nashville": "Nashville",
    "New Orleans": "New Orleans",
    "New York": "New York",
    "North Pole": "North Pole",
    "Oakland": "San Francisco",
    "Orlando": "Orlando",
    "Philadelphia": "Philadelphia",
    "Phoenix": "Phoenix",
    "Roma": "Rome",
    "Roxbury Crossing": "Boston",
    "San Antonio": "San Antonio",
    "San Diego": "San Diego",
    "San Francisco": "San Francisco",
    "San Jose": "San Francisco",
    "Savannah": "Savannah",
    "Scottsdale": "Phoenix",
    "Tempe": "Phoenix",
    "Toronto": "Toronto",
    "Vancouver": "Vancouver",
    "Washington": "Washington",
    "Wilton Manors": "Fort Lauderdale",
}


def get_source() -> S3Location:
    source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_building_aggregation_s3_key,
    )
    return source


def get_destination() -> S3Location:
    dest = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_combined_building_with_features_s3_key,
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


def get_sonder_walkscore_data(sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    query = queries.get_query("sonder walkscores")
    walkscore_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return walkscore_df


def get_sonder_trulia_neighborhood_data(sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    query = queries.get_query("sonder trulia neighborhood")
    trulia_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return trulia_df


def get_sonder_airbnb_ratings_data(sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    query = queries.get_query("sonder airbnb reviews aggregated by building-bed-sleep")
    airbnb_ratings_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return airbnb_ratings_df


def get_sonder_building_features_data(sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    query = queries.get_query("sonder building features")
    building_features_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return building_features_df


def get_walkscore_columns(building_df: pd.DataFrame, walkscore_data: pd.DataFrame) -> pd.DataFrame:
    columns = ["walk_score", "transit_score", "bike_score"]

    # Extract relevant columns for each building ID
    merged = building_df[["building_id"]].merge(walkscore_data, how="left", on="building_id")
    walkscore_columns_df = merged[columns]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    walkscore_columns_df.reindex_like(building_df)
    return walkscore_columns_df


def get_trulia_columns(building_df: pd.DataFrame, trulia_data: pd.DataFrame) -> pd.DataFrame:
    columns = ["neighborhood_id", "neighborhood"]

    # Extract relevant columns for each building ID
    merged = building_df[["building_id"]].merge(trulia_data, how="left", on="building_id")
    trulia_columns_df = merged[columns]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    trulia_columns_df.reindex_like(building_df)

    # Rename columns
    trulia_columns_df.rename(
        columns={
            "neighborhood_id": "trulia_neighborhood_id",
            "neighborhood": "trulia_neighborhood",
        },
        inplace=True,
    )
    return trulia_columns_df


def get_airbnb_ratings_columns(
    building_df: pd.DataFrame, airbnb_ratings_data: pd.DataFrame
) -> pd.DataFrame:
    columns = [
        "number_of_reviews",
        "rating_overall",
        "rating_communication",
        "rating_accuracy",
        "rating_cleanliness",
        "rating_checkin",
        "rating_location",
    ]

    # Extract relevant columns for each building ID
    merged = building_df[["building_bed_sleep_id"]].merge(
        airbnb_ratings_data, how="left", on="building_bed_sleep_id"
    )
    airbnb_ratings_columns_df = merged[columns]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    airbnb_ratings_columns_df.reindex_like(building_df)
    return airbnb_ratings_columns_df


def get_building_feature_columns(
    building_df: pd.DataFrame, building_feature_data: pd.DataFrame
) -> pd.DataFrame:
    columns = [
        "first_unit_live_date",
        "latest_unit_live_date",
        "first_unit_approx_dead_date",
        "latest_unit_approx_dead_date",
        "address",
        "latitude",
        "longitude",
        "pool",
        "gym",
        "outdoor_space",
        "bedrooms",
        "sleeps",
        "number_of_units",
    ]

    # Extract relevant columns for each building ID
    merged = building_df[["building_bed_sleep_id"]].merge(
        building_feature_data, how="left", on="building_bed_sleep_id"
    )
    building_feature_columns_df = merged[columns]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    building_feature_columns_df.reindex_like(building_df)
    return building_feature_columns_df


def _clean_combined_data(combined_df: pd.DataFrame) -> pd.DataFrame:
    combined_df = combined_df[OUTPUT_COLUMNS]
    return combined_df


def get_markets(combined_df: pd.DataFrame) -> pd.Series:
    markets = combined_df["city"].map(CITY_TO_MARKET)
    return markets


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

    additional_data = get_additional_building_data()
    combined_df = augment_building_data(building_df, *additional_data)

    if save_filename is not None:
        logger.info("Writing output datafile locally: %s", save_filename)
        combined_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push aggregated building performance data to S3
        destination = get_destination()
        logger.info(
            "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
        )
        push_to_s3(combined_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


def augment_building_data(
    building_df, airbnb_ratings_data, building_feature_data, trulia_data, walkscore_data
):
    combined_df = building_df.copy()

    walkscore_columns = get_walkscore_columns(combined_df, walkscore_data)
    combined_df = combined_df.join(walkscore_columns)

    trulia_columns = get_trulia_columns(combined_df, trulia_data)
    combined_df = combined_df.join(trulia_columns)

    airbnb_ratings_columns = get_airbnb_ratings_columns(combined_df, airbnb_ratings_data)
    combined_df = combined_df.join(airbnb_ratings_columns)

    building_feature_columns = get_building_feature_columns(combined_df, building_feature_data)
    combined_df = combined_df.join(building_feature_columns)

    combined_df["market"] = get_markets(combined_df)

    combined_df = _clean_combined_data(combined_df)
    return combined_df


def get_additional_building_data():
    # Get third party data from Snowflake
    sonder_snowflake = get_sonder_snowflake_connection()
    # Get relevant data from Snowflake
    try:
        walkscore_data = get_sonder_walkscore_data(sonder_snowflake)
        trulia_data = get_sonder_trulia_neighborhood_data(sonder_snowflake)
        airbnb_ratings_data = get_sonder_airbnb_ratings_data(sonder_snowflake)
        building_feature_data = get_sonder_building_features_data(sonder_snowflake)
    finally:
        sonder_snowflake.close()
    return airbnb_ratings_data, building_feature_data, trulia_data, walkscore_data


if __name__ == "__main__":
    main()
