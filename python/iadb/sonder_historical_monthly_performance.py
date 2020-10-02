import os
from typing import List, Dict, Any, Iterable

from dengbase.sonder_snowflake import SonderSnowflake

from python.iadb import queries
import pandas as pd

SHORT_TERM_RENTAL_REVENUE_COLUMN = "str_monthly_revenue_usd"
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


def get_sonder_historical_monthly_performance(
    warehouse="DATA_ETL", role="PROD_READONLY"
) -> List[Dict[str, Any]]:
    snow = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USERNAME"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=warehouse,
        role=role,
    )
    try:
        results = snow.ret_query(queries.sonder_unit_monthly_performance_query)
    finally:
        snow.close()
    return results


def create_dataframe(query_results: List[Dict[str, Any]]) -> pd.DataFrame:
    """Convert the query results into a pandas dataframe

    :param query_results: A list of dictionaries (one for each row returned by Snowflake)
    :return: Pandas dataframe of the query results with the following properties:
        - All column names converted to lower case
        - Multi-level index of ``unit_id`` and ``month_date``
        - Index sorted by ``unit_id`` then ``month_date``
    """
    raw_df = pd.DataFrame(query_results)

    if raw_df.empty:
        raise ValueError("Query results are empty!")

    # Convert all column names to lower case
    raw_df.columns = [column_name.lower() for column_name in raw_df.columns]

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


def add_ramp_indices(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Add a column of coefficients defining the typical reduction of RevPAR
        for new units as they "ramp-up". The coefficients are defined for
        each month, starting from the first month with revenue and rising to 1.0.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A copy of the input dataframe with an extra column "ramp_index"
    """
    # Find first month of the ramp is the first month with short-term rental revenue
    short_term_rental_revenue = unit_df[SHORT_TERM_RENTAL_REVENUE_COLUMN].cumsum()
    index_of_ramp_start = short_term_rental_revenue.searchsorted(0, side="right")

    # Pad months before start of ramp with zeros
    padded_ramp_indices = [0] * index_of_ramp_start + RAMP_INDICES

    # Add indices to ramp indices to align with the dataframe
    ramp_indices = pd.Series(dict(zip(unit_df.index, padded_ramp_indices)))

    # Create dataframe including ramp coefficients
    ramped_unit_df = unit_df.copy()
    ramped_unit_df["ramp_index"] = ramp_indices

    # Fill months without a ramp coefficient with a value of 1.0
    ramped_unit_df["ramp_index"].fillna(value=1.0, inplace=True)
    return ramped_unit_df


def add_seasonality_indices(
    unit_df: pd.DataFrame, seasonality_indices: Dict[int, float]
) -> pd.DataFrame:
    """Add a column of seasonality indices providing the relative RevPARs
         of different months of the year.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param seasonality_indices: A dictionary mapping month to seasonality indices for the unit
    :return: A copy of the input dataframe with an extra column "seasonality_index"
    """
    seasoned_unit_df = unit_df.copy()
    seasoned_unit_df["seasonality_index"] = [
        seasonality_indices[month_date.month]
        for month_date in unit_df.index.get_level_values("month_date")
    ]
    return seasoned_unit_df


def get_all_seasonality_indices(query_results):
    seasonality_indices = {}
    for row in query_results:
        indices = seasonality_indices.setdefault((row["CITY"], row["BR_COUNT"]), {})
        indices[row["MONTH"]] = row["SEASONALITY_INDEX"]
    return seasonality_indices


def query_seasonality_indices(
    warehouse="DATA_ETL", role="PROD_READONLY"
) -> List[Dict[str, Any]]:
    snow = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USERNAME"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=warehouse,
        role=role,
    )
    try:
        results = snow.ret_query(queries.market_seasonality_indices_query)
    finally:
        snow.close()
    return results


def add_adjusted_revenues(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Compute all possible adjustments to short term rental revenue.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with additional columns for deseasonalized revenue,
        deramped revenue, and fully adjusted revenue
    """
    adjusted_unit_df = unit_df.rename(
        columns={"str_monthly_revenue_usd": "unadjusted_str"}
    )

    adjusted_unit_df["deseasonalized_str"] = (
        adjusted_unit_df["unadjusted_str"] / adjusted_unit_df["seasonality_index"]
    ).fillna(0)

    adjusted_unit_df["deramped_str"] = (
        adjusted_unit_df["unadjusted_str"] / adjusted_unit_df["ramp_index"]
    ).fillna(0)
    adjusted_unit_df["fully_adjusted_str"] = (
        adjusted_unit_df["deseasonalized_str"] / adjusted_unit_df["ramp_index"]
    ).fillna(0)
    return adjusted_unit_df


def get_sonder_unit_performance_data() -> pd.DataFrame:
    query_results = get_sonder_historical_monthly_performance()
    all_units_df = create_dataframe(query_results)
    return all_units_df


def add_trailing_twelve_month_bookable_days(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the input dataframe containing a column consisting
        of the number of bookable days in the previous 12 months

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with an additional column "bookable_days_ttm" for the
        trailing 12-month count of bookable days
    """
    bookable_ttm_df = unit_df.copy()

    bookable_days = bookable_ttm_df["bookable_days"]
    bookable_days_ttm = bookable_days.rolling(window=12, min_periods=1).sum()
    bookable_ttm_df["bookable_days_ttm"] = bookable_days_ttm.astype("int")
    return bookable_ttm_df


def add_trailing_twelve_month_booked_days(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the input dataframe containing a column consisting
        of the number of booked days in the previous 12 months

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with an additional column "booked_days_ttm" for the
        trailing 12-month count of booked days
    """
    booked_ttm_df = unit_df.copy()

    booked_days = booked_ttm_df["booked_days"]
    booked_days_ttm = booked_days.rolling(window=12, min_periods=1).sum()
    booked_ttm_df["booked_days_ttm"] = booked_days_ttm.astype("int")
    return booked_ttm_df


def _is_month_usable(unit_df: pd.DataFrame) -> pd.Series:
    """Return a pandas Series that specifies whether the month
    has enough bookable days to be considered usable.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas Series containing boolean values
    """
    return unit_df["bookable_days"] > 7


def add_trailing_twelve_month_fully_adjusted_str_revenue(
    unit_df: pd.DataFrame,
) -> pd.DataFrame:
    """Return a copy of the input dataframe containing a column that provides
    the trailing 12 month fully adjusted revenue.

    Note: This calculation ignores months with ≤ 7 bookable days.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with an additional column
        "fully_adjusted_str_ttm" containing total of the fully adjusted revenue
        over the previous 12 months
    """
    window_params = {"window": 12, "min_periods": 1}

    revenue = unit_df["fully_adjusted_str"] * _is_month_usable(unit_df)
    revenue_ttm = revenue.rolling(**window_params).sum()

    unit_df_with_revenue = unit_df.copy()
    unit_df_with_revenue["fully_adjusted_str_ttm"] = revenue_ttm
    return unit_df_with_revenue


def add_trailing_twelve_month_unadjusted_str_revenue(
    unit_df: pd.DataFrame,
) -> pd.DataFrame:
    """Return a copy of the input dataframe containing a column that provides
    the trailing 12 month unadjusted revenue.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with an additional column
        "unadjusted_str_ttm" containing total of the unadjusted revenue
        over the previous 12 months
    """
    window_params = {"window": 12, "min_periods": 1}

    unadjusted_revenue = unit_df["unadjusted_str"]
    unadjusted_revenue_ttm = unadjusted_revenue.rolling(**window_params).sum()

    unit_df_with_revenue = unit_df.copy()
    unit_df_with_revenue["unadjusted_str_ttm"] = unadjusted_revenue_ttm
    return unit_df_with_revenue


def add_official_trailing_twelve_month_str_revenue(
    unit_df: pd.DataFrame,
) -> pd.DataFrame:
    should_use_fully_adjusted = _has_too_few_trailing_twelve_month_bookable_days(
        unit_df
    )

    fully_adjusted_ttm_revenue = unit_df["fully_adjusted_str_ttm"]
    unadjusted_ttm_revenue = unit_df["unadjusted_str_ttm"]

    official_ttm_revenue = fully_adjusted_ttm_revenue.where(
        cond=should_use_fully_adjusted, other=unadjusted_ttm_revenue
    )

    unit_df_with_revenue = unit_df.copy()
    unit_df_with_revenue["official_str_ttm"] = official_ttm_revenue
    return unit_df_with_revenue


def add_trailing_twelve_month_revpar_estimate(unit_df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the input dataframe containing a column that provides
    an estimate of the RevPAR for the trailing 12 months.

    - If there are ≥300 bookable days in the trailing 12 months:
      estimated RevPAR = sum(revenue)/sum(bookable days)

    - If there are <300 bookable days in the trailing 12 months:
      estimated RevPAR = sum(fully adjusted revenue)/sum(bookable days in the contributing months)

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas dataframe with an additional column "revpar_estimate_ttm" containing
        the estimated RevPAR given the previous 12 months
    """
    should_use_unadjusted_revpar = _has_too_few_trailing_twelve_month_bookable_days(
        unit_df
    )

    fully_adjusted_revpar = unit_df["fully_adjusted_revpar_estimate_ttm"]
    unadjusted_revpar = unit_df["unadjusted_revpar_estimate_ttm"]

    revpar_estimate = fully_adjusted_revpar.where(
        cond=should_use_unadjusted_revpar, other=unadjusted_revpar
    )

    unit_df_with_revenue = unit_df.copy()
    unit_df_with_revenue["revpar_estimate_ttm"] = revpar_estimate
    return unit_df_with_revenue


def _has_too_few_trailing_twelve_month_bookable_days(
    unit_df: pd.DataFrame,
) -> pd.Series:
    bookable_days = unit_df["bookable_days"]
    usable_bookable_days = bookable_days * _is_month_usable(unit_df)
    usable_bookable_days_ttm = usable_bookable_days.rolling(
        window=12, min_periods=1
    ).sum()

    has_too_few_bookable_days = usable_bookable_days_ttm < 300
    return has_too_few_bookable_days


def add_official_bookable_days_ttm(unit_df: pd.DataFrame) -> pd.DataFrame:
    too_few_bookable_days_ttm = _has_too_few_trailing_twelve_month_bookable_days(
        unit_df
    )
    too_few_bookable_days_in_current_month = ~_is_month_usable(unit_df)

    official_bookable_days = unit_df["bookable_days"].copy()
    official_bookable_days[
        too_few_bookable_days_in_current_month & too_few_bookable_days_ttm
    ] = None

    window_params = {"window": 12, "min_periods": 1}
    official_bookable_days_ttm = official_bookable_days.rolling(**window_params).sum()

    official_bookable_df = unit_df.copy()
    official_bookable_df[
        "official_bookable_days_ttm"
    ] = official_bookable_days_ttm
    return official_bookable_df


def prepare_data(all_units_df: pd.DataFrame) -> pd.DataFrame:
    query_results = query_seasonality_indices()
    all_seasonality_indices = get_all_seasonality_indices(query_results)

    all_units = []
    for unit_df in iterate_over_units(all_units_df):
        city = unit_df["city"].iloc[0]
        bedroom_count = unit_df["bedroom_count"].iloc[0]

        unit_df = add_ramp_indices(unit_df)

        seasonality_indices = all_seasonality_indices[city, bedroom_count]
        unit_df = add_seasonality_indices(unit_df, seasonality_indices)

        unit_df = add_adjusted_revenues(unit_df)
        unit_df = add_official_bookable_days_ttm(unit_df)
        unit_df = add_trailing_twelve_month_bookable_days(unit_df)
        unit_df = add_trailing_twelve_month_booked_days(unit_df)
        unit_df = add_trailing_twelve_month_fully_adjusted_str_revenue(unit_df)
        unit_df = add_trailing_twelve_month_unadjusted_str_revenue(unit_df)
        unit_df = add_official_trailing_twelve_month_str_revenue(unit_df)

        # unit_df = add_trailing_twelve_month_revpar_estimate(unit_df)

        all_units.append(unit_df)

    all_prepared_units_df = pd.concat(all_units).reset_index()
    return all_prepared_units_df


def main():
    all_units_df = get_sonder_unit_performance_data()
    prepared_units_df = prepare_data(all_units_df)


if __name__ == "__main__":
    main()
