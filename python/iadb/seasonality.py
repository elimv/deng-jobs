import os
import pandas as pd
from collections import defaultdict
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Any, Dict, List, Optional

from python.iadb import queries
from python.snowflake_default_config import get_snowflake_default_config


def get_all_seasonality_indices(
    query_results: List[Dict[str, Any]],
) -> Dict[str, Dict[int, Dict[int, float]]]:
    """Reformat seasonality indices as return by a Snowflake query into a mapping
        of city-bedroom_count to monthly seasonality indices

    :param query_results: A list of rows for seasonality indices
        - one row for each city-bedroom_count-month combination
    :return: A dictionary mapping city-bedroom_count to seasonality indices
    """
    seasonality_indices: Dict[str, Dict[int, Dict[int, float]]] = defaultdict(dict)
    for row in query_results:
        indices = seasonality_indices[row["CITY"]].setdefault(row["BR_COUNT"], {})
        indices[row["MONTH"]] = row["SEASONALITY_INDEX"]
    return seasonality_indices


def query_seasonality_indices() -> List[Dict[str, Any]]:
    """Query Snowflake for seasonality indices for all cities

    :return: A list of rows for seasonality indices - one row for each
        city-bedroom_count-month combination
    """
    snowflake_default_config = get_snowflake_default_config()

    snow = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        role=os.environ["SNOWFLAKE_ROLE"],
        database=snowflake_default_config.database,
        schema=snowflake_default_config.schema,
    )
    try:
        query = queries.get_query("market seasonality indices")
        results = snow.ret_query(query)
    finally:
        snow.close()
    return results


def get_seasonality_indices(
    df: pd.DataFrame,
    seasonality_index_by_month: Dict[int, float],
    *,
    index_level_name="month_date",
) -> pd.Series:
    """Get seasonality indices providing the relative RevPARs of different months of the year.

    :param df: A pandas dataframe of the monthly performance of a single location
        (e.g. airbnb property, sonder unit)
    :param seasonality_index_by_month: A dict mapping month to seasonality indices for the unit
    :param index_level_name: Name of the index level to use (Default: 'month_date')
    :return: Seasonality indices aligned to the input dataframe
    """
    aligned_seasonality_indices = [
        seasonality_index_by_month[month_date.month]
        for month_date in df.index.get_level_values(index_level_name)
    ]

    return pd.Series(index=df.index, data=aligned_seasonality_indices)


def select_seasonality_indices(
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
    city: str,
    bedroom_count: int,
    minimum_alternative_bedroom_count: Optional[int] = None,
) -> Dict[int, float]:
    """Select the appropriate seasonality indices for the specified city and bedroom count

    :param all_seasonality_indices: A dictionary of monthly seasonality indices for each
        city and bedroom count
    :param city: Name of city to get seasonality indices for
    :param bedroom_count: Number of bedrooms to get seasonality indices for
    :param minimum_alternative_bedroom_count: If no seasonality indices exist
        (Default: don't consider alternatives)
    :return: Dictionary mapping each month to seasonality index
    """
    if minimum_alternative_bedroom_count is None:
        minimum_alternative_bedroom_count = bedroom_count
    minimum_alternative_bedroom_count = min(minimum_alternative_bedroom_count, bedroom_count)

    for br in range(bedroom_count, minimum_alternative_bedroom_count - 1, -1):
        try:
            return all_seasonality_indices[city][br]
        except KeyError:
            pass

    error_message = f"No seasonality indices found for city='{city}', bedroom_count={bedroom_count}"
    if minimum_alternative_bedroom_count < bedroom_count:
        error_message += (
            f"; Also no alternatives found with bedroom_count >= "
            f"{minimum_alternative_bedroom_count}"
        )
    raise ValueError(error_message)
