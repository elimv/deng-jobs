import numpy as np
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Any, Dict

from python.iadb import queries
from python.iadb.utils import extract_columns


def get_dataframe_from_database(
    sonder_snowflake: SonderSnowflake, query_name: str, **additional_query_parameters: str
) -> pd.DataFrame:
    """Query snowflake database and construct a dataframe from the results

    :param sonder_snowflake: An active SonderSnowflake DB connection
    :param query_name: The name of the query to use
    :return: A pandas dataframe of the query results
        (Note: column names are converted to lower case)
    """
    logger.info("Getting data with query '%s", query_name)
    query = queries.get_query(query_name, **additional_query_parameters)
    df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return df


def augment_dataframe(
    input_df: pd.DataFrame,
    configurations: Dict[str, Any],
    sonder_snowflake: SonderSnowflake,
    **additional_query_parameters: str,
) -> pd.DataFrame:
    augmented_df = input_df.copy(deep=True)

    for additional_data_source in configurations["additional_data_sources"]:
        logger.info("Augmenting with '%s' data", additional_data_source["name"])
        additional_data = get_dataframe_from_database(
            sonder_snowflake=sonder_snowflake,
            query_name=additional_data_source["query_name"],
            **additional_query_parameters,
        )
        columns = extract_columns(
            augmented_df,
            additional_data,
            columns_to_include=additional_data_source["columns_to_include"],
            join_on=additional_data_source["join_on"],
        )
        values_to_replace = additional_data_source.get("values_to_replace", {})
        for (name, replacement_values) in columns.items():
            bad_values = values_to_replace.get(name, [])
            series = augmented_df.get(name, pd.Series(index=augmented_df.index, name=name))

            has_replacement_value = replacement_values.notnull()
            is_missing_or_bad_value = series.isnull() | series.isin(bad_values)
            should_replace = has_replacement_value & is_missing_or_bad_value
            should_keep_value = ~should_replace

            series.where(should_keep_value, other=replacement_values, inplace=True)

            output_type = additional_data[name].dtype
            augmented_df[name] = _convert_series_dtype(output_type, series)

    return augmented_df


def _convert_series_dtype(output_type: np.dtype, series: pd.Series) -> pd.Series:
    # In pandas there NaN values are not allowed in integer series/columns so we need to use floats
    if output_type == np.dtype("int64") and series.isnull().all():
        output_type = np.dtype("float64")
    converted_series = series.astype(output_type)
    return converted_series
