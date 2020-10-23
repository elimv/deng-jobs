import click
import pandas as pd

from dengbase.logger import logger

from python.iadb.constants import Constants
from python.iadb.utils import S3Location, pull_from_s3, push_to_s3


def get_source() -> S3Location:
    source = S3Location(
        bucket=Constants.bucket_name,
        key="investment_analyst_database/sonder_forecasting/sonder-unit-performance.csv",
    )
    return source


def get_destination() -> S3Location:
    dest = S3Location(
        bucket=Constants.bucket_name,
        key="investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation.csv",
    )
    return dest


def get_dataframe_from_s3(source: S3Location) -> pd.DataFrame:
    unit_df = pull_from_s3(source)
    unit_df["month_date"] = pd.to_datetime(unit_df["month_date"])
    return unit_df


def get_dataframe_from_file(input_filename: str) -> pd.DataFrame:
    unit_df = pd.read_csv(input_filename, parse_dates=["month_date"])
    return unit_df


def aggregate_to_building_bed_sleep_level(unit_df: pd.DataFrame) -> pd.DataFrame:
    group_keys = ["city", "building_bed_sleep_id", "month_date"]
    grouper = unit_df.groupby(by=group_keys, sort=True)

    building_df = grouper.agg(
        {
            "unadjusted_str_ttm": "mean",
            "booked_days_ttm": "mean",
            "bookable_days_ttm": "mean",
            "official_str_ttm": "sum",
            "official_bookable_days_ttm": "sum",
        }
    )
    building_df.reset_index(inplace=True)

    building_df["ttm_occupancy"] = (
        building_df["booked_days_ttm"] / building_df["bookable_days_ttm"]
    )
    building_df["ttm_revpar"] = (
        building_df["unadjusted_str_ttm"] / building_df["bookable_days_ttm"]
    )
    building_df["ttm_adjusted_revpar"] = (
        building_df["official_str_ttm"] / building_df["official_bookable_days_ttm"]
    )

    building_df = _clean_up_dataframe(building_df)
    return building_df


def _clean_up_dataframe(building_df):
    # Drop unnecessary columns
    building_df = building_df.drop(
        columns=["official_str_ttm", "official_bookable_days_ttm"]
    )
    # Rename columns
    building_df = building_df.rename(
        columns={
            "month_date": "report_date",
            "unadjusted_str_ttm": "ttm_revenue",
            "booked_days_ttm": "ttm_booked_days",
            "bookable_days_ttm": "ttm_bookable_days",
        },
    )
    # Reorder columns
    building_df = building_df[
        [
            "city",
            "building_bed_sleep_id",
            "report_date",
            "ttm_revenue",
            "ttm_booked_days",
            "ttm_bookable_days",
            "ttm_occupancy",
            "ttm_revpar",
            "ttm_adjusted_revpar",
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
        upload_csv_to_s3 = False
    else:
        source = get_source()
        unit_df = get_dataframe_from_s3(source)

    building_df = aggregate_to_building_bed_sleep_level(unit_df)

    if save_filename is not None:
        building_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push aggregated building performance data to S3
        destination = get_destination()
        push_to_s3(building_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
