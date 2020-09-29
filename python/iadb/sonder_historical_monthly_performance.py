import os
from collections import defaultdict
from functools import lru_cache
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
    )
    adjusted_unit_df["deramped_str"] = (
        adjusted_unit_df["unadjusted_str"] / adjusted_unit_df["ramp_index"]
    )
    adjusted_unit_df["fully_adjusted_str"] = (
        adjusted_unit_df["deseasonalized_str"] / adjusted_unit_df["ramp_index"]
    )
    return adjusted_unit_df


def get_sonder_unit_performance_data() -> pd.DataFrame:
    query_results = get_sonder_historical_monthly_performance()
    all_units_df = create_dataframe(query_results)
    return all_units_df


def prepare_data(all_units_df: pd.DataFrame) -> pd.DataFrame:
    query_results = query_seasonality_indices()
    all_seasonality_indices = get_all_seasonality_indices(query_results)

    for unit_df in iterate_over_units(all_units_df):
        city = unit_df["city"].iloc[0]
        bedroom_count = unit_df["bedroom_count"].iloc[0]

        unit_df = add_ramp_indices(unit_df)

        seasonality_indices = all_seasonality_indices[city, bedroom_count]
        unit_df = add_seasonality_indices(unit_df, seasonality_indices)

        units_df = add_adjusted_revenues(unit_df)

        return unit_df


def main():
    all_units_df = get_sonder_unit_performance_data()
    prepared_units_df = prepare_data(all_units_df)


if __name__ == "__main__":
    main()
