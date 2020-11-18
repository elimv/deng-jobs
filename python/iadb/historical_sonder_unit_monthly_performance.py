import click
import os
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Dict, Iterable, Tuple

from python.iadb import performance_calculation_tools as perfcalc
from python.iadb import queries, seasonality, utils
from python.iadb.constants import Constants

RAMP_INDICES = [
    0.720,
    0.870,
    0.920,
    0.945,
    0.960,
    0.970,
    0.977,
    0.983,
    0.987,
    0.990,
    0.993,
    0.995,
    0.997,
    0.999,
    1.000,
]

COLUMNS_TO_RETURN = [
    "unit_id",
    "month_date",
    "building_id",
    "building_bed_sleep_id",
    "city",
    "bedroom_count",
    "booked_days",
    "bookable_days",
    "is_month_usable",
    "unadjusted_str_revenue_local",
    "ramp_index",
    "seasonality_index",
    "fully_adjusted_str_revenue_local",
    "booked_days_ttm",
    "bookable_days_ttm",
    "number_of_months_included_in_ttm",
    "number_of_months_adjusted_in_ttm",
    "unadjusted_str_revenue_local_ttm",
    "fully_adjusted_str_revenue_local_ttm",
    "official_str_revenue_local_ttm",
    "local_currency",
]


def get_sonder_historical_monthly_performance(
    sonder_snowflake: SonderSnowflake,
) -> pd.DataFrame:
    """Query Snowflake database and create dataframe of results

    :param sonder_snowflake: A SonderSnowflake object with an open database connection
    :return: Pandas dataframe of the query results with the following properties:
        - All column names converted to lower case
        - Multi-level index of ``unit_id`` and ``month_date``
        - Index sorted by ``unit_id`` then ``month_date``
    """
    query = queries.get_query("sonder unit monthly performance")
    raw_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)

    if raw_df.empty:
        raise ValueError("Dataframe is empty! No data returned by query")

    indices = ["unit_id", "month_date"]
    try:
        prepared_df = raw_df.sort_values(indices).set_index(indices)
    except KeyError as exc:
        expected = "', '".join(indices)
        raise ValueError(
            f"Could not set dataframe index! Excepted to find columns named '{expected}' "
            f"(missing {exc})"
        ) from exc
    return prepared_df


def iterate_over_units(all_units_df: pd.DataFrame) -> Iterable[pd.DataFrame]:
    """Break out each unit from a dataframe containing multiple units

    :param all_units_df: Information for all units
    :return: An iterable consisting of each individual unit
    """
    for unit_id, unit_df in all_units_df.groupby(level="unit_id"):
        yield unit_df


def _is_month_usable(unit_df: pd.DataFrame) -> pd.Series:
    """Return a pandas Series that specifies whether the month
    has enough bookable days to be considered usable.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas Series containing boolean values
    """
    return unit_df["bookable_days"] > 7


def _has_too_few_trailing_twelve_month_bookable_days(
    unit_df: pd.DataFrame,
) -> pd.Series:
    """Compute a series of boolean values specifying when there are too few
        bookable days in the previous 12 months.

        This helper function applies the heuristic to be used to select
        whether adjusted/unadjusted revenues should be reported.

    :param unit_df: A pandas DataFrame of performance for a single unit
        containing a `bookable_days` column
    :return: A dataframe reporting the heuristic for "too few bookable days"
    """
    usable_bookable_days_ttm = utils.trailing_twelve_month(
        unit_df["bookable_days"], selector=unit_df["is_month_usable"]
    )

    has_too_few_bookable_days = usable_bookable_days_ttm < 300
    return has_too_few_bookable_days


def prepare_data(
    all_units_df: pd.DataFrame,
    all_seasonality_indices: Dict[Tuple[str, int], Dict[int, float]],
) -> pd.DataFrame:
    """Given data for units and seasonality indices, compute adjusted revenues, bookable days, booked days
        for trailing twelve month windows for every unit/month combination.

    :param all_units_df: A pandas DataFrame of basic unit information (in local currency)
    :param all_seasonality_indices: A dictionary of montly seasonality indices for each city
    :return: A pandas DataFrame of prepared data (adjusted and unadjusted trailing twelve month performance)
        for all units.
    """
    all_units = []
    for unit_df in iterate_over_units(all_units_df):
        city = unit_df["city"].iloc[0]
        bedroom_count = unit_df["bedroom_count"].iloc[0]
        unit_id = unit_df.index.get_level_values("unit_id")[0]
        logger.info(
            "Computing historical performance for unit_id=%d (city='%s'; bedroom count=%d)",
            unit_id,
            city,
            bedroom_count,
        )
        if (city, bedroom_count) not in all_seasonality_indices:
            # Skip units for which there are no seasonality indices
            logger.warning(
                "Skipping unit (ID: %d)! No seasonality indices for city='%s'; bedroom count=%d",
                unit_id,
                city,
                bedroom_count,
            )
            continue
        unit_seasonality_index_by_month = all_seasonality_indices[city, bedroom_count]
        unit_df.rename(
            columns={"str_monthly_revenue_local": "unadjusted_str_revenue_local"}, inplace=True
        )

        unit_df["ramp_index"] = perfcalc.get_ramp_indices(
            unit_df, revenue_column_name="unadjusted_str_revenue_local"
        )
        unit_df["seasonality_index"] = seasonality.get_seasonality_indices(
            unit_df, unit_seasonality_index_by_month
        )

        unit_df["is_month_usable"] = _is_month_usable(unit_df)

        unit_df["bookable_days_ttm"] = utils.trailing_twelve_month(
            unit_df["bookable_days"], selector=unit_df["is_month_usable"]
        )
        unit_df["booked_days_ttm"] = utils.trailing_twelve_month(
            unit_df["booked_days"], selector=unit_df["is_month_usable"]
        )

        unit_df["number_of_months_included_in_ttm"] = utils.trailing_twelve_month(
            unit_df["is_month_usable"].astype("int")
        )

        should_use_fully_adjusted = _has_too_few_trailing_twelve_month_bookable_days(unit_df)
        unit_df["number_of_months_adjusted_in_ttm"] = utils.trailing_twelve_month(
            should_use_fully_adjusted.astype("int"), selector=unit_df["is_month_usable"]
        )

        unit_df["unadjusted_str_revenue_local_ttm"] = utils.trailing_twelve_month(
            unit_df["unadjusted_str_revenue_local"], selector=unit_df["is_month_usable"]
        )

        unit_df["deseasonalized_str_local"] = perfcalc.get_deseasonalized_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_revenue_local"
        )
        unit_df["deramped_str_local"] = perfcalc.get_deramped_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_revenue_local"
        )

        unit_df["fully_adjusted_str_revenue_local"] = perfcalc.get_fully_adjusted_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_revenue_local"
        )
        unit_df["fully_adjusted_str_revenue_local_ttm"] = utils.trailing_twelve_month(
            unit_df["fully_adjusted_str_revenue_local"], selector=unit_df["is_month_usable"]
        )

        unit_df["official_str_revenue_local_ttm"] = perfcalc.get_ttm_official_str_revenue(
            unit_df,
            adjusted_revenue_column_name="fully_adjusted_str_revenue_local_ttm",
            unadjusted_revenue_column_name="unadjusted_str_revenue_local_ttm",
        )

        all_units.append(unit_df)

    all_prepared_units_df = pd.concat(all_units).reset_index()
    return all_prepared_units_df[COLUMNS_TO_RETURN]


def get_destination() -> utils.S3Location:
    """Get the location of the destination file from S3 (i.e. the unit-level performance data)
    The destination is a CSV file of Sonder unit-level trailing twelve month performance.
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_unit_performance_s3_key,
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
    sonder_snowflake = utils.get_sonder_snowflake_connection()

    # Get relevant data from Snowflake
    try:
        all_units_df = get_sonder_historical_monthly_performance(sonder_snowflake)
        seasonalities_query_results = seasonality.query_seasonality_indices()
    finally:
        sonder_snowflake.close()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    # Compute historical monthly performance of sonder units
    prepared_units_df = prepare_data(all_units_df, all_seasonality_indices)

    if save_filename is not None:
        logger.info("Writing output datafile locally: %s", save_filename)
        prepared_units_df.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        # Push prepared unit performance data to S3
        destination = get_destination()
        logger.info(
            "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
        )

        utils.push_to_s3(prepared_units_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
