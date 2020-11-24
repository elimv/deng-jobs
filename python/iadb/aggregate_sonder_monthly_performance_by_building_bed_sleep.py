import click
import os
import pandas as pd
from dengbase.logger import logger

from python.iadb.constants import Constants
from python.iadb.utils import S3Location, pull_from_s3, push_to_s3


def get_source() -> S3Location:
    """Get the location of the source file from S3 (i.e. the input file for our aggregation)
    The source is the Sonder unit performance CSV file.
    """
    source = S3Location(
        bucket=os.environ["S3_BUCKET"], key=Constants.sonder_unit_performance_s3_key
    )
    return source


def get_destination() -> S3Location:
    """Get the location of the destination file from S3 (i.e. the output location for our aggregation)
    The destination is the Sonder building-bed-sleep-level performance CSV file.
    """

    dest = S3Location(
        bucket=os.environ["S3_BUCKET"], key=Constants.sonder_building_aggregation_s3_key
    )
    return dest


def get_dataframe_from_s3(source: S3Location) -> pd.DataFrame:
    """Pull CSV data from S3 and convert columns appropriately.

    :param source: S3 location (bucket and key) of the source file
    :return: A pandas dataframe
    """
    logger.info("Reading remote data file from S3: bucket=%s; key=%s", source.bucket, source.key)
    unit_df = pull_from_s3(source)
    unit_df["month_date"] = pd.to_datetime(unit_df["month_date"])
    return unit_df


def get_dataframe_from_file(input_filename: str) -> pd.DataFrame:
    """Read CSV data from file and convert columns appropriately.

    :param input_filename: Path to the CSV file to read
    :return: A pandas dataframe
    """
    logger.info("Reading local data file: %s", input_filename)
    unit_df = pd.read_csv(input_filename, parse_dates=["month_date"])
    return unit_df


def aggregate_to_building_bed_sleep_level(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate unit performance over building-bed-sleep

    :param unit_df: A pandas dataframe of unit-level performance of Sonder units
    :return: A pandas dataframe of aggregated build-bed-sleep-level performance
    """
    logger.info("Aggregating unit-level data to building-bed-sleep-level")
    logger.info("Number of rows in unit-level dataframe: %d", len(unit_df))
    group_keys = ["city", "building_id", "building_bed_sleep_id", "month_date", "local_currency"]
    grouper = unit_df.groupby(by=group_keys, sort=True)

    building_df = grouper.agg(
        {
            "unadjusted_str_revenue_local_ttm": "sum",
            "fully_adjusted_str_revenue_local_ttm": "sum",
            "unit_id": "count",
            "booked_days_ttm": "sum",
            "bookable_days_ttm": "sum",
            "official_str_revenue_local_ttm": "sum",
            "number_of_months_included_in_ttm": "sum",
            "number_of_months_adjusted_in_ttm": "sum",
        }
    )
    building_df.reset_index(inplace=True)

    building_df["ttm_occupancy"] = building_df["booked_days_ttm"] / building_df["bookable_days_ttm"]
    building_df["ttm_unadjusted_str_revpar_local"] = (
        building_df["unadjusted_str_revenue_local_ttm"] / building_df["bookable_days_ttm"]
    )
    building_df["ttm_fully_adjusted_str_revpar_local"] = (
        building_df["fully_adjusted_str_revenue_local_ttm"] / building_df["bookable_days_ttm"]
    )
    building_df["ttm_official_str_revpar_local"] = (
        building_df["official_str_revenue_local_ttm"] / building_df["bookable_days_ttm"]
    )
    logger.info("Number of rows in building-bed-sleep-level dataframe: %d", len(building_df))

    building_df = _clean_up_dataframe(building_df)
    return building_df


def _clean_up_dataframe(building_df: pd.DataFrame) -> pd.DataFrame:
    """Clean up dataframe by dropping unnecessary columns, renaming columns,
        and reordering columns.

    :param building_df: A pandas dataframe of aggregated building-bed-sleep level performance
    :return: A cleaned-up version of the input pandas dataframe
    """
    logger.info("Cleaning building-bed-sleep-level dataframe")
    # Rename columns
    building_df = building_df.rename(
        columns={
            "month_date": "report_date",
            "unit_id": "number_of_units_included",
            "unadjusted_str_revenue_local_ttm": "sum_of_ttm_unadjusted_str_revenue_local",
            "fully_adjusted_str_revenue_local_ttm": "sum_of_ttm_fully_adjusted_str_revenue_local",
            "official_str_revenue_local_ttm": "sum_of_ttm_official_str_revenue_local",
            "booked_days_ttm": "sum_of_ttm_booked_days",
            "bookable_days_ttm": "sum_of_ttm_bookable_days",
            "number_of_months_included_in_ttm": "number_of_unit_months_included",
            "number_of_months_adjusted_in_ttm": "number_of_adjusted_unit_months_included",
        },
    )
    # Reorder columns
    building_df = building_df[
        [
            "city",
            "building_id",
            "building_bed_sleep_id",
            "report_date",
            "number_of_units_included",
            "number_of_unit_months_included",
            "number_of_adjusted_unit_months_included",
            "sum_of_ttm_unadjusted_str_revenue_local",
            "sum_of_ttm_fully_adjusted_str_revenue_local",
            "sum_of_ttm_official_str_revenue_local",
            "sum_of_ttm_booked_days",
            "sum_of_ttm_bookable_days",
            "ttm_occupancy",
            "ttm_unadjusted_str_revpar_local",
            "ttm_fully_adjusted_str_revpar_local",
            "ttm_official_str_revpar_local",
            "local_currency",
        ]
    ]
    return building_df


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
        unit_df = get_dataframe_from_file(input_filename)
        if upload_csv_to_s3:
            logger.warning("Disabling results upload to S3 because input file is local!")
        upload_csv_to_s3 = False
    else:
        source = get_source()
        unit_df = get_dataframe_from_s3(source)

    building_df = aggregate_to_building_bed_sleep_level(unit_df)

    if save_filename is not None:
        logger.info("Writing output datafile locally: %s", save_filename)
        building_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push aggregated building performance data to S3
        destination = get_destination()
        logger.info(
            "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
        )
        push_to_s3(building_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
