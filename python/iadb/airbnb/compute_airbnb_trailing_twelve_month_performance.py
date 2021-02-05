from dataclasses import dataclass

import click
import json
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from python.iadb import performance_calculation_tools as perfcalc
from python.iadb import seasonality, utils
from python.iadb.airbnb import (
    get_airbnb_monthly_performance_manifest_location,
    get_city_performance_filename,
    get_city_performance_location,
    get_job_run_name,
)
from python.iadb.constants import Constants
from python.iadb.performance_calculation_tools import (
    has_too_few_trailing_twelve_month_bookable_days,
    is_month_usable,
)
from python.iadb.queries import get_query
from python.iadb.seasonality import select_seasonality_indices
from python.iadb.utils import validate_no_duplicates

CONFIGURATION_PATH = (
    Path(__file__).parent
    / "compute_airbnb_trailing_twelve_month_performance_data_configurations.yaml"
)
MINIMUM_ALTERNATIVE_BEDROOM_COUNT = 3


@dataclass
class Lodging:
    id: str
    city: str
    performance: pd.DataFrame
    bedroom_count: Optional[int] = None


def _compute_ttm_performance_for_city(
    monthly_performance: pd.DataFrame,
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
) -> List[pd.DataFrame]:
    """Compute the trailing-twelve-month performance for a single city.

    :param monthly_performance: The raw monthly performance for all airbnb properties in a city
    :param all_seasonality_indices: A dictionary of monthly seasonality indices for each city
    :return: A list of prepared pandas DataFrames, one for each property
    """
    all_properties = []
    for airbnb_property in iterate_over_properties(monthly_performance):
        property_df = airbnb_property.performance

        property_df.set_index(["property_id", "reporting_month"], inplace=True)

        # Duplicated data implies there is an error with the query or database
        validate_no_duplicates(property_df.index)

        logger.info(
            "Computing historical performance for property_id=%s (city='%s'; bedroom count=%d)",
            airbnb_property.id,
            airbnb_property.city,
            airbnb_property.bedroom_count,
        )
        if airbnb_property.bedroom_count is None:
            logger.warning("Skipping property (ID: %s)! Bedroom count is None")
            continue

        try:
            property_seasonality_index_by_month = select_seasonality_indices(
                all_seasonality_indices,
                city=airbnb_property.city,
                bedroom_count=airbnb_property.bedroom_count,
                minimum_alternative_bedroom_count=MINIMUM_ALTERNATIVE_BEDROOM_COUNT,
            )
        except ValueError:
            # Skip properties for which there are no seasonality indices
            logger.warning(
                "Skipping property (ID: %s)! No seasonality indices for city='%s'; bedroom count=%d",
                airbnb_property.id,
                airbnb_property.city,
                airbnb_property.bedroom_count,
            )
            continue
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


def iterate_over_properties(all_properties_df: pd.DataFrame) -> Iterable[Lodging]:
    """Break out each property from a dataframe containing multiple properties

    :param all_properties_df: Information for all properties
    :return: An iterable consisting of each individual property
    """
    for property_id, property_df in all_properties_df.groupby(by="property_id"):
        try:
            city = str(_get_first_non_null_value(property_df, "city"))
            bedroom_count = int(_get_first_non_null_value(property_df, "bedroom_count"))
        except ValueError as exc:
            logger.warn("Skipping property (ID=%s): %s", property_id, str(exc))
        else:
            airbnb_property = Lodging(
                id=str(property_id), city=city, bedroom_count=bedroom_count, performance=property_df
            )
            yield airbnb_property


def _get_first_non_null_value(df: pd.DataFrame, column_name: str) -> Any:
    non_null_values = df[column_name].dropna()
    if non_null_values.empty:
        raise ValueError(
            f"Could not get first non-null value from dataframe for column '{column_name}'! "
            f"No non-null values."
        )
    return non_null_values.iloc[0]


def compute_airbnb_performance_for_city(
    city: str,
    configurations: Dict[str, Any],
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
) -> pd.DataFrame:
    """Query Snowflake for the raw monthly performance of airbnb properties in a given city,
        then compute and assemble the trailing-twelve-month performance of the properties.

    :param city: The name of the city for which to compute data
    :param configurations: The dict of configurations for this script.
    :param all_seasonality_indices: A dictionary of monthly seasonality indices for each city
    :return: A pandas DataFrame containing prepared monthly performance for all catalogued airbnb properties
        in the city
    """
    logger.info("Computing airbnb performance for city: %s", city)

    sonder_snowflake = utils.get_sonder_snowflake_connection()
    try:
        monthly_performance = get_monthly_airbnb_data(city, sonder_snowflake)
    finally:
        sonder_snowflake.close()

    all_properties = _compute_ttm_performance_for_city(monthly_performance, all_seasonality_indices)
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


def generate_performance_results_manifest(
    city_results_info: List[Dict[str, str]], job_run: str
) -> Dict[str, Any]:
    results_manifest: Dict[str, Any] = {
        "job_run": job_run,
    }

    city_results = []
    for info in city_results_info:
        city_results.append(
            {
                "city": info["city"],
                "file_name": get_city_performance_filename(info["city"]),
                "job_run": job_run,
            }
        )
    results_manifest["city_results"] = city_results
    return results_manifest


@click.command()
@click.option(
    "--base-output-path",
    default=None,
    type=click.Path(writable=True, file_okay=False),
    help="Path at which to save CSV files locally. (Default: save to present working directory)",
)
@click.option(
    "--no-s3",
    "upload_csv_to_s3",
    is_flag=True,
    default=True,
    help="Do not push the resulting CSV file to S3 (Default: push to S3)",
)
def main(base_output_path: Union[str, Path], upload_csv_to_s3: bool):
    if base_output_path is None:
        base_output_path = Path.cwd()
    else:
        base_output_path = Path(base_output_path)

    configurations = utils.load_configurations(CONFIGURATION_PATH)

    job_run_name = get_job_run_name()
    output_directory = _create_output_directory(base_output_path, job_run_name)

    seasonalities_query_results = seasonality.query_seasonality_indices()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    all_city_performance_info = []
    for city in configurations["cities"]:
        if city not in all_seasonality_indices:
            logger.warn("Skipping city '%s'! No seasonality indices", city)
            continue
        airbnb_performance = compute_airbnb_performance_for_city(
            city,
            configurations=configurations,
            all_seasonality_indices=all_seasonality_indices,
        )
        output_path = _write_city_performance_data(airbnb_performance, city, output_directory)
        all_city_performance_info.append({"city": city, "path": output_path})

    results_manifest = generate_performance_results_manifest(
        city_results_info=all_city_performance_info, job_run=job_run_name
    )
    _write_airbnb_performance_manifest(base_output_path, results_manifest)

    if upload_csv_to_s3:
        for info in results_manifest["city_results"]:
            _push_airbnb_city_performance_to_s3(base_output_path, info["city"], job_run_name)

        # Push results manifest to S3
        destination = get_airbnb_monthly_performance_manifest_location()
        logger.info(
            "Writing airbnb monthly performance results manifest to S3: bucket=%s; key=%s",
            destination.bucket,
            destination.key,
        )
        utils.push_string_to_s3(json.dumps(results_manifest, indent=2), destination=destination)
    else:
        logger.warning("Skipping writing results to S3!")


def _write_city_performance_data(
    airbnb_performance: pd.DataFrame, city: str, output_directory: Path
) -> Path:
    output_path = output_directory / get_city_performance_filename(city)
    logger.info(
        "Writing airbnb monthly performance for city locally: city=%s; path=%s",
        city,
        output_path,
    )
    airbnb_performance.to_csv(output_path, index=False)
    return output_path


def _create_output_directory(base_output_path, job_run_name):
    output_directory = base_output_path / job_run_name
    output_directory.mkdir(parents=True, exist_ok=True)
    return output_directory


def _push_airbnb_city_performance_to_s3(
    base_output_path: Path, city: str, job_run_name: str
) -> None:
    destination = get_city_performance_location(city=city, job_run=job_run_name)
    # Push city's prepared property performance data to S3
    logger.info(
        "Writing airbnb monthly performance to S3 for city: city=%s, bucket=%s; key=%s",
        city,
        destination.bucket,
        destination.key,
    )
    file_name = get_city_performance_filename(city)
    file_path = base_output_path / job_run_name / file_name
    utils.push_file_to_s3(str(file_path), destination)


def _write_airbnb_performance_manifest(base_output_path, results_manifest):
    results_manifest_filename = (
        base_output_path / Constants.airbnb_performance_results_manifest_file_name
    )
    logger.info(
        "Writing airbnb monthly performance results manifest locally: %s", results_manifest_filename
    )
    with open(results_manifest_filename, "w") as ff:
        json.dump(results_manifest, ff, indent=2)


if __name__ == "__main__":
    main()
