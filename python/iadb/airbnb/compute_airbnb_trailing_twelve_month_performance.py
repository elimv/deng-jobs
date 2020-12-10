import click
import os
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from python.iadb import performance_calculation_tools as perfcalc
from python.iadb import seasonality, utils
from python.iadb.constants import Constants
from python.iadb.performance_calculation_tools import (
    has_too_few_trailing_twelve_month_bookable_days,
    is_month_usable,
)
from python.iadb.queries import get_query

CONFIGURATION_PATH = (
    Path(__file__).parent
    / "compute_airbnb_trailing_twelve_month_performance_data_configurations.yaml"
)


def _compute_ttm_performance_for_city(
    monthly_performance: pd.DataFrame,
    bedroom_count_to_seasonality_indices: Dict[int, Dict[int, float]],
) -> List[pd.DataFrame]:
    """Compute the trailing-twelve-month performance for a single city.

    :param monthly_performance: The raw monthly performance for all airbnb properties in a city
    :param bedroom_count_to_seasonality_indices: Seasonality indices for each bedroom count for the given city
    :return: A list of prepared pandas DataFrames, one for each property
    """
    all_properties = []
    for property_id, property_df in iterate_over_properties(monthly_performance):
        property_df.set_index(["property_id", "reporting_month"], inplace=True)

        city = property_df["city"].iloc[0]
        bedroom_count = property_df["bedroom_count"].iloc[0]
        logger.info(
            "Computing historical performance for property_id=%s (city='%s'; bedroom count=%d)",
            property_id,
            city,
            bedroom_count,
        )
        if bedroom_count not in bedroom_count_to_seasonality_indices:
            # Skip properties for which there are no seasonality indices
            logger.warning(
                "Skipping property (ID: %s)! No seasonality indices for city='%s'; bedroom count=%d",
                property_id,
                city,
                bedroom_count,
            )
            continue
        property_seasonality_index_by_month = bedroom_count_to_seasonality_indices[bedroom_count]
        property_df.rename(
            columns={
                "reservation_days": "booked_days",
                "revenue_local": "unadjusted_revenue_local",
            },
            inplace=True,
        )

        property_df["is_month_usable"] = is_month_usable(property_df)
        property_df["seasonality_index"] = seasonality.get_seasonality_indices(
            property_df, property_seasonality_index_by_month, index_level_name="reporting_month"
        )
        property_df["month_occupancy"] = property_df["booked_days"] / property_df["bookable_days"]

        property_df["ttm_bookable_days"] = utils.trailing_twelve_month(
            property_df["bookable_days"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )
        property_df["ttm_booked_days"] = utils.trailing_twelve_month(
            property_df["booked_days"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )
        property_df["ttm_blocked_days"] = utils.trailing_twelve_month(
            property_df["blocked_days"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )
        property_df["ttm_available_days"] = utils.trailing_twelve_month(
            property_df["available_days"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )
        property_df["ttm_number_of_reservations"] = utils.trailing_twelve_month(
            property_df["number_of_reservations"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )

        property_df["ttm_number_of_months_included"] = utils.trailing_twelve_month(
            property_df["is_month_usable"].astype("int"), index_level_name="reporting_month"
        )
        should_use_fully_adjusted = has_too_few_trailing_twelve_month_bookable_days(
            property_df, index_level_name="reporting_month"
        )
        property_df["ttm_number_of_months_adjusted"] = utils.trailing_twelve_month(
            should_use_fully_adjusted.astype("int"),
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )

        property_df["ttm_unadjusted_revenue_local"] = utils.trailing_twelve_month(
            property_df["unadjusted_revenue_local"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )
        property_df["fully_adjusted_revenue_local"] = perfcalc.get_deseasonalized_str_revenue(
            property_df, revenue_column_name="unadjusted_revenue_local"
        )
        property_df["ttm_fully_adjusted_revenue_local"] = utils.trailing_twelve_month(
            property_df["fully_adjusted_revenue_local"],
            selector=property_df["is_month_usable"],
            index_level_name="reporting_month",
        )

        property_df["ttm_official_revenue_local"] = perfcalc.get_ttm_official_str_revenue(
            property_df,
            adjusted_revenue_column_name="ttm_fully_adjusted_revenue_local",
            unadjusted_revenue_column_name="ttm_unadjusted_revenue_local",
            index_level_name="reporting_month",
        )

        property_df["ttm_unadjusted_revpar_local"] = (
            property_df["ttm_unadjusted_revenue_local"] / property_df["ttm_bookable_days"]
        )
        property_df["ttm_fully_adjusted_revpar_local"] = (
            property_df["ttm_fully_adjusted_revenue_local"] / property_df["ttm_bookable_days"]
        )
        property_df["ttm_official_revpar_local"] = (
            property_df["ttm_official_revenue_local"] / property_df["ttm_bookable_days"]
        )
        property_df["ttm_unadjusted_adr_local"] = (
            property_df["ttm_unadjusted_revenue_local"] / property_df["ttm_booked_days"]
        )
        property_df["ttm_fully_adjusted_adr_local"] = (
            property_df["ttm_fully_adjusted_revenue_local"] / property_df["ttm_booked_days"]
        )
        property_df["ttm_official_adr_local"] = (
            property_df["ttm_official_revenue_local"] / property_df["ttm_booked_days"]
        )
        property_df["ttm_occupancy"] = (
            property_df["ttm_booked_days"] / property_df["ttm_bookable_days"]
        )

        all_properties.append(property_df)
    return all_properties


def iterate_over_properties(all_properties_df: pd.DataFrame) -> Iterable[Tuple[int, pd.DataFrame]]:
    """Break out each property from a dataframe containing multiple properties

    :param all_properties_df: Information for all properties
    :return: An iterable consisting of each individual property
    """
    for property_id, property_df in all_properties_df.groupby(by="property_id"):
        yield property_id, property_df


def compute_airbnb_performance_for_city(
    city: str,
    configurations: Dict[str, Any],
    bedroom_count_to_seasonality_indices: Dict[int, Dict[int, float]],
) -> pd.DataFrame:
    """Query Snowflake for the raw monthly performance of airbnb properties in a given city,
        then compute and assemble the trailing-twelve-month performance of the properties.

    :param city: The name of the city for which to compute data
    :param configurations: The dict of configurations for this script.
    :param bedroom_count_to_seasonality_indices: Seasonality indices for each bedroom count for the given city
    :return: A pandas DataFrame containing prepared monthly performance for all catalogued airbnb properties
        in the city
    """
    logger.info(f"Computing airbnb performance for city: {city}")

    sonder_snowflake = utils.get_sonder_snowflake_connection()
    try:
        monthly_performance = get_monthly_airbnb_data(city, sonder_snowflake)
    finally:
        sonder_snowflake.close()

    all_properties = _compute_ttm_performance_for_city(
        monthly_performance, bedroom_count_to_seasonality_indices
    )
    if all_properties:
        ttm_performance = pd.concat(all_properties).reset_index()
        ttm_performance = ttm_performance[configurations["output_columns"]]
    else:
        ttm_performance = pd.DataFrame(columns=configurations["output_columns"])
    return ttm_performance


def get_monthly_airbnb_data(city: str, sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    """Query Snowflake database for monthly performance of airbnb properties.

    :param city: Name of the city for which to get data
    :param sonder_snowflake: A SonderSnowflake object with an open database connection
    :return: A pandas DataFrame of monthly performance for airbnb units in the requested city
    """
    query = get_query("airbnb monthly performance", city=city)
    property_performance_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)

    if property_performance_df.empty:
        raise ValueError("Dataframe is empty! No data returned by query")

    return property_performance_df


def get_destination() -> utils.S3Location:
    """Get the location of the destination file from S3 (i.e. the unit-level performance data)
    The destination is a CSV file of trailing twelve month performance for Airbnb properties.
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.airbnb_performance_s3_key,
    )
    return dest


@click.command()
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
def main(save_filename: str, upload_csv_to_s3: bool):
    configurations = utils.load_configurations(CONFIGURATION_PATH)

    seasonalities_query_results = seasonality.query_seasonality_indices()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    all_cities = []
    for city in configurations["cities"]:
        if city not in all_seasonality_indices:
            logger.warn("Skipping city '%s'! No seasonality indices", city)
            continue
        seasonality_indices = all_seasonality_indices[city]
        airbnb_performance = compute_airbnb_performance_for_city(
            city,
            configurations=configurations,
            bedroom_count_to_seasonality_indices=seasonality_indices,
        )
        all_cities.append(airbnb_performance)

    all_airbnb_performance_df = pd.concat(all_cities)

    if save_filename is not None:
        logger.info("Writing airbnb monthly performance locally: %s", save_filename)
        all_airbnb_performance_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push prepared unit performance data to S3
        destination = get_destination()
        logger.info(
            "Writing airbnb monthly performance to S3: bucket=%s; key=%s",
            destination.bucket,
            destination.key,
        )

        utils.push_to_s3(all_airbnb_performance_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
