import click
import os
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from itertools import takewhile, zip_longest
from typing import Any, Dict, Iterable, List, Tuple

from python.iadb import queries
from python.iadb.constants import Constants
from python.iadb.utils import S3Location, get_sonder_snowflake_connection, push_to_s3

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
    "booked_days_ttm",
    "bookable_days_ttm",
    "unadjusted_str_ttm_local",
    "fully_adjusted_str_ttm_local",
    "official_str_ttm_local",
    "official_bookable_days_ttm",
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


def get_ramp_indices(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Get coefficients defining the typical reduction of revenue for new units
    as they "ramp-up". The coefficients are specified by month.

    The indices are aligned with the data such that initial months with 0 revenue
    are ignored. In other words, the ramp indices start from the first month with
    revenue.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the revenue column
    :return: Ramp indices for the input dataframe
    """
    # Find first month of the ramp is the first month with short-term rental revenue
    short_term_rental_revenue = unit_df[revenue_column_name].cumsum()
    index_of_ramp_start = short_term_rental_revenue.searchsorted(0, side="right")

    # Pad months before start of ramp with zeros
    padded_ramp_indices = [0.0] * index_of_ramp_start + RAMP_INDICES

    # Add indices to ramp indices to align with the dataframe
    zipped = zip_longest(unit_df.index, padded_ramp_indices)
    indexed_data = takewhile(lambda el: el[0] is not None, zipped)
    ramp_indices = pd.Series(dict(indexed_data))

    # Fill months without a ramp coefficient with a value of 1.0
    ramp_indices.fillna(value=1.0, inplace=True)
    return ramp_indices


def get_seasonality_indices(
    unit_df: pd.DataFrame, seasonality_index_by_month: Dict[int, float]
) -> pd.Series:
    """Get seasonality indices providing the relative RevPARs of different months of the year.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param seasonality_index_by_month: A dictionary mapping month to seasonality indices for the unit
    :return: Seasonality indices aligned to the input dataframe
    """
    aligned_seasonality_indices = [
        seasonality_index_by_month[month_date.month]
        for month_date in unit_df.index.get_level_values("month_date")
    ]

    return pd.Series(index=unit_df.index, data=aligned_seasonality_indices)


def get_all_seasonality_indices(
    query_results: List[Dict[str, Any]]
) -> Dict[Tuple[str, int], Dict[int, float]]:
    """Reformat seasonality indices as return by a Snowflake query into a mapping
        of city-bedroom_count to monthly seasonality indices

    :param query_results: A list of rows for seasonality indices
        - one row for each city-bedroom_count-month combination
    :return: A dictionary mapping city-bedroom_count to seasonality indices
    """
    seasonality_indices: Dict[Tuple[str, int], Dict[int, float]] = {}
    for row in query_results:
        indices = seasonality_indices.setdefault((row["CITY"], row["BR_COUNT"]), {})
        indices[row["MONTH"]] = row["SEASONALITY_INDEX"]
    return seasonality_indices


def query_seasonality_indices(warehouse="DATA_ETL", role="PROD_READONLY") -> List[Dict[str, Any]]:
    """Query Snowflake for seasonality indices for all cities

    :param warehouse: Snowflake warehouse to use
    :param role: Snowflake role to use
    :return: A list of rows for seasonality indices - one row for each city-bedroom_count-month combination
    """
    snow = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=warehouse,
        role=role,
    )
    try:
        query = queries.get_query("market seasonality indices")
        results = snow.ret_query(query)
    finally:
        snow.close()
    return results


def get_deseasonalized_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute short term rental revenue adjusted for seasonality.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to deseasonalize
    :return: Revenue adjusted for seasonality for each row in the input dataframe
    """
    deramped_str = unit_df[revenue_column_name] / unit_df["seasonality_index"]
    return deramped_str.fillna(0)


def get_deramped_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute short term rental revenue adjusted for ramp-up of new units.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to deramp
    :return: Revenue adjusted for ramp-up for each row in the input dataframe
    """
    deramped_str = unit_df[revenue_column_name] / unit_df["ramp_index"]
    return deramped_str.fillna(0)


def get_fully_adjusted_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute fully adjusted short term rental revenue.

    Fully adjusted revenue is adjusted for seasonality and ramp-up.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to fully adjust
    :return: Fully adjusted revenue for each row in the input dataframe
    """
    adjustment = unit_df["ramp_index"] * unit_df["seasonality_index"]
    fully_adjusted_str = unit_df[revenue_column_name] / adjustment
    return fully_adjusted_str.fillna(0)


def _is_month_usable(unit_df: pd.DataFrame) -> pd.Series:
    """Return a pandas Series that specifies whether the month
    has enough bookable days to be considered usable.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas Series containing boolean values
    """
    return unit_df["bookable_days"] > 7


def get_ttm_official_str_revenue(
    unit_df: pd.DataFrame,
    *,
    unadjusted_revenue_column_name: str,
    adjusted_revenue_column_name: str,
) -> pd.Series:
    """Compute the "official" short-term rental revenue. The official revenue
        is selected from adjusted and unadjusted revenues based on whether
        there are sufficient number of bookable days over the previous 12 months.

        - If there are >= 300 bookable days over the last 12 months then revenue does
            not need to be adjusted
        - If there are < 300 bookable days over the last 12 months then revenue needs
            to be adjusted for account for seasonality (and ramp-up)

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param unadjusted_revenue_column_name: Name of the unadjusted revenue column
    :param adjusted_revenue_column_name: Name of the adjusted revenue column
    :return: A pandas Series containing the "official" revenue according to the heuristic
        described above
    """
    has_usable_month_in_last_year = trailing_twelve_month(_is_month_usable(unit_df))
    should_use_fully_adjusted = _has_too_few_trailing_twelve_month_bookable_days(unit_df)

    fully_adjusted_ttm_revenue = unit_df[adjusted_revenue_column_name]
    unadjusted_ttm_revenue = unit_df[unadjusted_revenue_column_name]

    official_ttm_revenue = fully_adjusted_ttm_revenue.where(
        cond=should_use_fully_adjusted, other=unadjusted_ttm_revenue
    ).copy()

    # If there are no usable months in the last 12 months,
    # then there should be no official ttm revenue
    official_ttm_revenue[~has_usable_month_in_last_year] = None

    return official_ttm_revenue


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
    bookable_days = unit_df["bookable_days"]
    usable_bookable_days = bookable_days * _is_month_usable(unit_df)
    usable_bookable_days_ttm = trailing_twelve_month(usable_bookable_days)

    has_too_few_bookable_days = usable_bookable_days_ttm < 300
    return has_too_few_bookable_days


def get_ttm_official_bookable_days(
    unit_df: pd.DataFrame,
) -> pd.Series:
    """Compute trailing twelve months for "official" bookable days.

    The "official" count of bookable days only includes months that either have
    1) >= 300 bookable days in the last 12 months, or 2) > 7 bookable days in
    the current month.


    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: trailing twelve months count of official bookable days
    """
    has_enough_bookable_days_in_month = _is_month_usable(unit_df)
    has_usable_month_in_last_year = trailing_twelve_month(has_enough_bookable_days_in_month)

    official_bookable_days = unit_df["bookable_days"].copy()

    month_should_be_included = has_enough_bookable_days_in_month | has_usable_month_in_last_year
    official_bookable_days[~month_should_be_included] = None

    bookable_days_should_be_excluded = (
        ~has_enough_bookable_days_in_month & has_usable_month_in_last_year
    )
    official_bookable_days[bookable_days_should_be_excluded] = 0

    official_bookable_days_ttm = trailing_twelve_month(official_bookable_days)
    return official_bookable_days_ttm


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
        unit_df.rename(columns={"str_monthly_revenue_local": "unadjusted_str_local"}, inplace=True)

        unit_df["ramp_index"] = get_ramp_indices(
            unit_df, revenue_column_name="unadjusted_str_local"
        )
        unit_df["seasonality_index"] = get_seasonality_indices(
            unit_df, unit_seasonality_index_by_month
        )
        unit_df["official_bookable_days_ttm"] = get_ttm_official_bookable_days(unit_df)
        unit_df["bookable_days_ttm"] = trailing_twelve_month(unit_df["bookable_days"])
        unit_df["booked_days_ttm"] = trailing_twelve_month(unit_df["booked_days"])

        unit_df["unadjusted_str_ttm_local"] = trailing_twelve_month(unit_df["unadjusted_str_local"])

        unit_df["deseasonalized_str_local"] = get_deseasonalized_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_local"
        )
        unit_df["deramped_str_local"] = get_deramped_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_local"
        )

        unit_df["fully_adjusted_str_local"] = get_fully_adjusted_str_revenue(
            unit_df, revenue_column_name="unadjusted_str_local"
        )
        unit_df["fully_adjusted_str_ttm_local"] = trailing_twelve_month(
            unit_df["fully_adjusted_str_local"]
        )

        unit_df["official_str_ttm_local"] = get_ttm_official_str_revenue(
            unit_df,
            adjusted_revenue_column_name="fully_adjusted_str_ttm_local",
            unadjusted_revenue_column_name="unadjusted_str_ttm_local",
        )

        all_units.append(unit_df)

    all_prepared_units_df = pd.concat(all_units).reset_index()
    return all_prepared_units_df[COLUMNS_TO_RETURN]


def trailing_twelve_month(series: pd.Series) -> pd.Series:
    """Given a time series compute and return the sum of the values from the previous 12 months.

    :param series: A pandas Series containing an index called `month_date`
    :returns: A pandas Series containing sum of trailing twelve month values
    """
    _series = pd.Series(data=series.values, index=series.index.get_level_values("month_date"))
    _resampled = _series.resample("MS").asfreq().fillna(0)

    window_params = {"window": 12, "min_periods": 1}
    output_dtype = series.dtype
    _resampled_ttm = _resampled.rolling(**window_params).sum()
    series_ttm = _resampled_ttm.reindex(series.index, level="month_date")
    series_ttm[series.isna()] = None
    return series_ttm.astype(output_dtype)


def get_destination() -> S3Location:
    """Get the location of the destination file from S3 (i.e. the unit-level performance data)
    The destination is a CSV file of Sonder unit-level trailing twelve month performance.
    """
    dest = S3Location(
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
    sonder_snowflake = get_sonder_snowflake_connection()

    # Get relevant data from Snowflake
    try:
        all_units_df = get_sonder_historical_monthly_performance(sonder_snowflake)
        seasonalities_query_results = query_seasonality_indices()
    finally:
        sonder_snowflake.close()
    all_seasonality_indices = get_all_seasonality_indices(seasonalities_query_results)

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

        push_to_s3(prepared_units_df, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
