import json
import os
from typing import Any, Dict

from python.iadb import utils
from python.iadb.constants import Constants
from python.iadb.utils import S3Location, pull_string_from_s3


def get_city_performance_filename(city: str) -> str:
    """Get the name of the results file for a given city

    :param city: Name of the city for which to get name of results file
    :returns: Name of the city's results file
    """
    formatted_city_name = city.lower().replace(" ", "_")
    filename = f"{formatted_city_name}-airbnb-performance.csv"
    return filename


def get_airbnb_monthly_performance_manifest_location() -> utils.S3Location:
    """Get the location of the manifest of all results written to S3.
    The destination is a JSON file listing locations on S3 for the results for each individual city
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.airbnb_monthly_performance_results_manifest_s3_key,
    )
    return dest


def get_augmented_airbnb_performance_manifest_location() -> utils.S3Location:
    """Get the location of the manifest of all results written to S3.
    The destination is a JSON file listing locations on S3 for the results for each individual city
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.airbnb_monthly_performance_results_manifest_s3_key,
    )
    return dest


def get_city_performance_location(city: str, job_run: str) -> utils.S3Location:
    filename = get_city_performance_filename(city)
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=f"{Constants.airbnb_performance_base_s3_key}/{job_run}/{filename}",
    )
    return dest


def get_augmented_city_data_location(city: str, job_run: str) -> utils.S3Location:
    filename = get_augmented_city_data_filename(city)
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=f"{Constants.airbnb_performance_base_s3_key}/{job_run}/{filename}",
    )
    return dest


def get_job_run_name():
    timestamp = utils.get_current_utc_datetime().isoformat(timespec="seconds")
    return f"job-run_{timestamp}"


def get_augmented_city_data_filename(city: str) -> str:
    """Get the name of the results file for a given city

    :param city: Name of the city for which to get name of augmented airbnb data file
    :returns: Name of the city's results file
    """
    formatted_city_name = city.lower().replace(" ", "_")
    filename = f"{formatted_city_name}-augmented-airbnb-data.csv"
    return filename


def read_json_from_s3(results_manifest_location: S3Location) -> Dict[str, Any]:
    results_manifest_json = pull_string_from_s3(results_manifest_location)
    results_manifest = json.loads(results_manifest_json)
    return results_manifest
