import click
import logging
import os
import pandas as pd
from dengbase.logger import logger
from pathlib import Path
from typing import Any, Dict, Optional, Union

from python.iadb import seasonality, utils
from python.iadb.hotel.data_providers import (
    HotelDataProvider,
    construct_compset_data,
    construct_data_store,
)
from python.iadb.hotel.data_providers.base import HotelCompsetData
from python.iadb.hotel.data_providers.data_store import HotelDataStore
from python.iadb.seasonality import select_seasonality_indices
from python.iadb.utils import Lodging, S3Location

CONFIGURATION_PATH = (
    Path(__file__).parent
    / "compute_str_hotel_trailing_twelve_month_performance_configurations.yaml"
)
HOTEL_BEDROOM_COUNT = 0  # Hotels are considered 0-bedroom units when selecting seasonality indices'

logger.setLevel(logging.INFO)


def compute_hotel_performance(
    hotel_data: HotelCompsetData,
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
    configurations: Dict[str, Any],
) -> pd.DataFrame:
    logger.info("Computing STR hotel performance")

    all_hotels = []
    for hotel in hotel_data.hotels():
        logger.info(f"Computing performance for hotel {hotel.id} in {hotel.city}")
        try:
            seasonality_index_by_month = select_seasonality_indices(
                all_seasonality_indices,
                city=hotel.city,
                bedroom_count=HOTEL_BEDROOM_COUNT,
            )
        except ValueError:
            # Skip units for which there are no seasonality indices
            logger.warning(
                "Skipping hotel (ID: %s)! No seasonality indices for city='%s'; bedroom count=%d",
                hotel.id,
                hotel.city,
                HOTEL_BEDROOM_COUNT,
            )
            continue
        ttm_compset_performance = _compute_hotel_ttm_performance(
            hotel, seasonality_indices=seasonality_index_by_month
        )

        all_hotels.append(ttm_compset_performance)
    ttm_performance = pd.concat(all_hotels).reset_index()
    finalized_ttm_performance = _finalize_hotel_performance(ttm_performance, configurations)
    return finalized_ttm_performance


def _compute_hotel_ttm_performance(
    hotel: Lodging, seasonality_indices: Dict[int, float]
) -> pd.DataFrame:
    performance_df = hotel.performance
    performance_df.set_index(["hotel_id", "reporting_month"], inplace=True)

    performance_df["seasonality_index"] = seasonality.get_seasonality_indices(
        performance_df, seasonality_indices, index_level_name="reporting_month"
    )
    performance_df["compset_fully_adjusted_revenue_local"] = (
        performance_df["compset_unadjusted_revenue_local"] / performance_df["seasonality_index"]
    )

    month_is_included = performance_df["compset_unadjusted_revenue_local"] > 0
    performance_df["ttm_number_of_months_included"] = utils.trailing_twelve_month(
        month_is_included.astype("int"), index_level_name="reporting_month"
    )

    performance_df["compset_month_occupancy"] = (
        performance_df["compset_booked_days"] / performance_df["compset_bookable_days"]
    )
    performance_df["ttm_compset_bookable_days"] = utils.trailing_twelve_month(
        performance_df["compset_bookable_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_booked_days"] = utils.trailing_twelve_month(
        performance_df["compset_booked_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_unadjusted_revenue_local"] = utils.trailing_twelve_month(
        performance_df["compset_unadjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_fully_adjusted_revenue_local"] = utils.trailing_twelve_month(
        performance_df["compset_fully_adjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )

    should_use_fully_adjusted = performance_df["ttm_number_of_months_included"] < 10
    performance_df["ttm_compset_official_revenue_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        .where(
            cond=should_use_fully_adjusted,
            other=performance_df["ttm_compset_unadjusted_revenue_local"],
        )
        .copy()
    )

    performance_df["ttm_compset_unadjusted_revpar_local"] = (
        performance_df["ttm_compset_unadjusted_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )
    performance_df["ttm_compset_fully_adjusted_revpar_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )
    performance_df["ttm_compset_official_revpar_local"] = (
        performance_df["ttm_compset_official_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )

    performance_df["ttm_compset_unadjusted_adr_local"] = (
        performance_df["ttm_compset_unadjusted_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )
    performance_df["ttm_compset_fully_adjusted_adr_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )
    performance_df["ttm_compset_official_adr_local"] = (
        performance_df["ttm_compset_official_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )

    performance_df["ttm_compset_occupancy"] = (
        performance_df["ttm_compset_booked_days"] / performance_df["ttm_compset_bookable_days"]
    )

    return performance_df


def _finalize_hotel_performance(performance_df, configurations: Dict[str, Any]) -> pd.DataFrame:
    performance_df = performance_df.reset_index(drop=False)
    performance_df = performance_df[configurations["output_columns"]]
    return performance_df


@click.command()
@click.option(
    "--local-input-path",
    default=None,
    type=click.Path(readable=True, file_okay=False),
    help="Read hotel performance files from a local directory "
    "at the provided path. Note: Doing this will automatically set the `--no-s3` flag. "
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
@click.option(
    "--config-file",
    "configuration_path",
    required=True,
    type=click.Path(readable=True, dir_okay=False, exists=True),
    help="Path to the configuration file to use",
)
def main(
    local_input_path: Optional[Union[str, Path]],
    save_filename: str,
    upload_csv_to_s3: bool,
    configuration_path: str,
):
    if local_input_path is not None:
        local_input_path = Path(local_input_path)

    if local_input_path and upload_csv_to_s3:
        logger.warning("Disabling results upload to S3 because input file is local!")
        upload_csv_to_s3 = False

    configurations = utils.load_configurations(configuration_path)
    hotel_data_provider_name = configurations["provider"]

    seasonalities_query_results = seasonality.query_seasonality_indices()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    provider = HotelDataProvider[hotel_data_provider_name]
    raw_hotel_performance = read_hotel_data(provider=provider, local_input_path=local_input_path)
    hotel_performance = compute_hotel_performance(
        raw_hotel_performance, all_seasonality_indices, configurations
    )

    output_results(hotel_performance, save_filename, upload_csv_to_s3, configurations["data_store"])


def read_hotel_data(
    provider: HotelDataProvider, local_input_path: Optional[Path]
) -> HotelCompsetData:

    data_source: Union[Path, HotelDataStore]

    if local_input_path is None:
        data_source = construct_data_store(provider=provider)
    else:
        data_source = local_input_path
    raw_hotel_performance = construct_compset_data(provider=provider, data_source=data_source)
    return raw_hotel_performance


def output_results(
    hotel_performance: pd.DataFrame,
    save_filename: str,
    upload_csv_to_s3: bool,
    data_store_configs: Dict[str, str],
) -> None:
    if save_filename is not None:
        save_results_to_disk(hotel_performance, save_filename)

    if upload_csv_to_s3:
        upload_results_to_s3(hotel_performance, data_store_configs)
    else:
        logger.warning("Skipping writing results to S3!")


def save_results_to_disk(hotel_performance, save_filename):
    logger.info("Writing output datafile locally: %s", save_filename)
    hotel_performance.to_csv(save_filename, index=False)


def upload_results_to_s3(hotel_performance: pd.DataFrame, data_store_configs: Dict[str, str]):
    # Push prepared unit performance data to S3
    s3_key = f"{data_store_configs['base_s3_key']}/{data_store_configs['performance_filename']}"
    destination = S3Location(bucket=os.environ["S3_BUCKET"], key=s3_key)

    logger.info(
        "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
    )
    utils.push_to_s3(hotel_performance, destination)


if __name__ == "__main__":
    main()
