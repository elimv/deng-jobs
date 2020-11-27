import os
import pandas as pd
from collections import defaultdict
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Any, Dict, List, Tuple

from python.iadb import queries


def get_all_seasonality_indices(
    query_results: List[Dict[str, Any]]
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


def get_seasonality_indices(
    df: pd.DataFrame,
    seasonality_index_by_month: Dict[int, float],
    *,
    index_level_name="month_date",
) -> pd.Series:
    """Get seasonality indices providing the relative RevPARs of different months of the year.

    :param df: A pandas dataframe of the monthly performance of a single location (e.g. airbnb property, sonder unit)
    :param seasonality_index_by_month: A dictionary mapping month to seasonality indices for the unit
    :param index_level_name: Name of the index level to use (Default: 'month_date')
    :return: Seasonality indices aligned to the input dataframe
    """
    aligned_seasonality_indices = [
        seasonality_index_by_month[month_date.month]
        for month_date in df.index.get_level_values(index_level_name)
    ]

    return pd.Series(index=df.index, data=aligned_seasonality_indices)
