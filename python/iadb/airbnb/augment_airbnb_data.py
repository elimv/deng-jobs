import click
import json
import os
import pandas as pd
from dengbase.logger import logger
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from python.iadb import utils
from python.iadb.airbnb import (
    get_airbnb_monthly_performance_manifest_location,
    get_augmented_airbnb_performance_manifest_location,
    get_augmented_city_data_filename,
    get_augmented_city_data_location,
    get_city_performance_location,
)
from python.iadb.augment import get_dataframe_from_database
from python.iadb.constants import Constants
from python.iadb.utils import (
    S3Location,
    extract_columns,
    get_current_utc_datetime,
    get_sonder_snowflake_connection,
    load_configurations,
    pull_from_s3,
    pull_string_from_s3,
)

CONFIGURATION_PATH = Path(__file__).parent / "augment_airbnb_data_configurations.yaml"


def get_destination() -> S3Location:
    """Get the location of the destination file from S3 (i.e. the augmented data)
    The destination is a CSV file of Airbnb property performance augmented with
    third-party data and other property details.
    """
    dest = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.airbnb_performance_augmented_with_features_s3_key,
    )
    return dest


def read_city_performance_dataframe(
    city_info: Dict[str, Any], local_input_path: Optional[Path]
) -> pd.DataFrame:
    if local_input_path:
        # Read from local file
        input_filename = Path(local_input_path) / city_info["job_run"] / city_info["file_name"]
        properties_df = _get_dataframe_from_file(input_filename)
    else:
        # Read from S3
        source = get_city_performance_location(city_info["city"], city_info["job_run"])
        properties_df = _get_dataframe_from_s3(source)
    return properties_df


def _get_dataframe_from_file(input_filename: str) -> pd.DataFrame:
    """Read CSV data from file and convert columns appropriately.

    :param input_filename: Path to the CSV file to read
    :return: A pandas dataframe
    """
    logger.info("Reading local data file: %s", input_filename)
    building_df = pd.read_csv(input_filename, parse_dates=["reporting_month"])
    return building_df


def _get_dataframe_from_s3(source: S3Location) -> pd.DataFrame:
    """Pull CSV data from S3 and convert columns appropriately.

    :param source: S3 location (bucket and key) of the source file
    :return: A pandas dataframe
    """
    logger.info("Reading remote data file from S3: bucket=%s; key=%s", source.bucket, source.key)
    building_df = pull_from_s3(source)

    building_df["report_date"] = pd.to_datetime(building_df["reporting_month"])
    return building_df


def augment_airbnb_data_for_city(
    properties_df: pd.DataFrame, configurations: Dict[str, Any], city: str
) -> pd.DataFrame:
    """Given a pandas dataframe of Sonder building information, augment it with
        additional data, as specified in the configurations provided.

    :param properties_df: A dataframe of airbnb property performance for a given city that should be augmented
    :param configurations: Configurations specifying what data should be used to
        augment the input data and how to present the output data
    :param city: Name of the city for which to augment airbnb data
    :return: An augmented, cleaned pandas dataframe
    """
    augmented_df = properties_df.copy()

    sonder_snowflake = get_sonder_snowflake_connection()
    try:
        for additional_data_source in configurations["additional_data_sources"]:
            logger.info("Augmenting with '%s' data", additional_data_source["name"])
            additional_data = get_dataframe_from_database(
                sonder_snowflake=sonder_snowflake,
                query_name=additional_data_source["query_name"],
                city=city,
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

    # Create created-on column
    augmented_df["createdon"] = get_current_utc_datetime()

    # Clean up dataframe
    augmented_df = augmented_df[configurations["output_columns"]]

    return augmented_df


def read_results_manifest(local_input_path: Optional[Path]) -> Dict[str, Any]:
    if local_input_path:
        results_manifest_path = (
            local_input_path / Constants.airbnb_performance_results_manifest_file_name
        )
        results_manifest = _read_results_manifest_from_file(results_manifest_path)
    else:
        results_manifest_location = get_airbnb_monthly_performance_manifest_location()
        results_manifest = _read_results_manifest_from_s3(results_manifest_location)
    return results_manifest


def _read_results_manifest_from_file(results_manifest_path: Path) -> Dict[str, Any]:
    with open(results_manifest_path, "r") as ff:
        results_manifest = json.load(ff)
    return results_manifest


def _read_results_manifest_from_s3(results_manifest_location: S3Location) -> Dict[str, Any]:
    results_manifest_json = pull_string_from_s3(results_manifest_location)
    results_manifest = json.loads(results_manifest_json)
    return results_manifest


def _write_augmented_city_data(
    augmented_df: pd.DataFrame, city: str, output_directory: Path
) -> Path:
    output_path = output_directory / get_augmented_city_data_filename(city)
    logger.info(
        "Writing augmented airbnb data for city locally: city=%s; path=%s",
        city,
        output_path,
    )
    augmented_df.to_csv(output_path, index=False)
    return output_path


def _create_output_directory(base_output_path, job_run_name):
    output_directory = base_output_path / job_run_name
    output_directory.mkdir(parents=True, exist_ok=True)
    return output_directory


def generate_augment_results_manifest(
    city_info: List[Dict[str, str]], job_run: str
) -> Dict[str, Any]:
    results_manifest: Dict[str, Any] = {
        "job_run": job_run,
    }

    city_results = []
    for info in city_info:
        city_results.append(
            {
                "city": info["city"],
                "file_name": get_augmented_city_data_filename(info["city"]),
                "job_run": job_run,
            }
        )
    results_manifest["city_results"] = city_results
    return results_manifest


def _write_augmented_airbnb_data_manifest(
    base_output_path: Path, results_manifest: Dict[str, Any]
) -> None:
    results_manifest_filename = (
        base_output_path / Constants.airbnb_performance_results_manifest_file_name
    )
    logger.info(
        "Writing augmented airbnb monthly performance results manifest locally: %s",
        results_manifest_filename,
    )
    with open(results_manifest_filename, "w") as ff:
        json.dump(results_manifest, ff, indent=2)


def _push_augmented_airbnb_city_performance_to_s3(
    base_output_path: Path, city: str, job_run_name: str
) -> None:
    destination = get_augmented_city_data_location(city=city, job_run=job_run_name)
    # Push city's augment airbnb data to S3
    logger.info(
        "Writing augment airbnb data to S3 for city: city=%s, bucket=%s; key=%s",
        city,
        destination.bucket,
        destination.key,
    )
    file_name = get_augmented_city_data_filename(city)
    file_path = base_output_path / job_run_name / file_name
    utils.push_file_to_s3(str(file_path), destination)


@click.command()
@click.option(
    "--local-input-path",
    default=None,
    type=click.Path(readable=True, file_okay=False),
    help="Read airbnb property performance from CSV files locally from sub-directories of the provided path. "
    "Note: Doing this will automatically set the `--no-s3` flag. (Default: read CSV files from S3)",
)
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
def main(
    local_input_path: Optional[Union[str, Path]],
    base_output_path: Union[str, Path],
    upload_csv_to_s3: bool,
):
    if local_input_path is not None:
        local_input_path = Path(local_input_path)
        if upload_csv_to_s3:
            logger.warning("Disabling results upload to S3 because input file is local!")
        upload_csv_to_s3 = False

    if base_output_path is None:
        base_output_path = Path.cwd()
    else:
        base_output_path = Path(base_output_path)

    configurations = load_configurations(CONFIGURATION_PATH)

    results_manifest = read_results_manifest(local_input_path)
    job_run_name: str = results_manifest["job_run"]
    output_directory = _create_output_directory(base_output_path, job_run_name)

    all_city_augmented_info = []
    for city_info in results_manifest["city_results"]:
        properties_df = read_city_performance_dataframe(city_info, local_input_path)
        augmented_df = augment_airbnb_data_for_city(
            properties_df, configurations, city_info["city"]
        )
        output_path = _write_augmented_city_data(augmented_df, city_info["city"], output_directory)
        all_city_augmented_info.append({"city": city_info["city"], "path": output_path})

    augment_results_manifest = generate_augment_results_manifest(
        city_info=all_city_augmented_info, job_run=results_manifest["job_run"]
    )
    _write_augmented_airbnb_data_manifest(base_output_path, augment_results_manifest)

    if upload_csv_to_s3:
        for info in augment_results_manifest["city_results"]:
            _push_augmented_airbnb_city_performance_to_s3(
                base_output_path, info["city"], job_run_name
            )

        # Push aggregated building performance data to S3
        destination = get_augmented_airbnb_performance_manifest_location()
        logger.info(
            "Writing augmented airbnb performance manifest to S3: bucket=%s; key=%s",
            destination.bucket,
            destination.key,
        )
        utils.push_string_to_s3(json.dumps(results_manifest, indent=2), destination=destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
