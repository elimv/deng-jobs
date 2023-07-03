from dataclasses import dataclass

import datetime
import io
import os
import pandas as pd
import yaml
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Union


class S3Location(NamedTuple):
    bucket: str
    key: str

    def __str__(self):
        return f"s3://{self.bucket}/{self.key}"


def pull_from_s3(source: S3Location, **kwargs) -> pd.DataFrame:
    buffer = buffer_from_s3(source)
    df = pd.read_csv(buffer, encoding="utf-8", **kwargs)
    return df


def buffer_from_s3(source: S3Location) -> io.BytesIO:
    buffer = io.BytesIO()
    s3 = S3Hook()
    s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

    # Rewind the buffer and read the contents
    buffer.seek(0)
    return buffer


def buffer_from_local_file(path: Union[str, Path]) -> io.BytesIO:
    buffer = io.BytesIO()

    with open(path, "rb") as ff:
        buffer.write(ff.read())

    # Rewind the buffer and read the contents
    buffer.seek(0)
    return buffer


def pull_string_from_s3(source: S3Location) -> str:
    buffer = io.BytesIO()
    s3 = S3Hook()
    s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

    # Rewind the buffer and read the contents
    buffer.seek(0)
    return buffer.read().decode("utf-8")


def push_to_s3(prepared_units_df: pd.DataFrame, destination: S3Location):
    csv_string = prepared_units_df.to_csv(index=False)
    s3 = S3Hook()
    s3.load_string(
        csv_string,
        key=destination.key,
        bucket_name=destination.bucket,
        replace=True,
    )


def push_string_to_s3(data: str, destination: S3Location):
    s3 = S3Hook()
    s3.load_string(
        data,
        key=destination.key,
        bucket_name=destination.bucket,
        replace=True,
    )


def push_file_to_s3(file_path: str, destination: S3Location):
    s3 = S3Hook()
    s3.load_file(
        filename=file_path,
        key=destination.key,
        bucket_name=destination.bucket,
        replace=True,
    )


def get_sonder_snowflake_connection(
    schema: str = "IA_FORECASTING", **kwargs: str
) -> SonderSnowflake:
    """Return an active connection to the Sonder Snowflake database. The details of the connection
    are read from environment variables:
    - SNOWFLAKE_USER
    - SNOWFLAKE_PASSWORD
    - SNOWFLAKE_ACCOUNT
    - SNOWFLAKE_DATABASE
    - SNOWFLAKE_WAREHOUSE
    - SNOWFLAKE_ROLE

    :param schema: The schema to connect to. This is required for creating views
        in a specific schema (Default: IA_FORECASTING)
    """
    database = kwargs.get("database") or os.environ["SNOWFLAKE_DATABASE"]

    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        database=database,
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        role=os.environ["SNOWFLAKE_ROLE"],
        schema=schema,
    )
    return sonder_snowflake


def get_current_utc_datetime() -> datetime.datetime:
    """Get datetime in UTC to be used for specifying when dataset is created"""
    return datetime.datetime.utcnow()


def load_configurations(configuration_path: Union[str, Path]) -> Dict[str, Any]:
    """Load YAML configurations that specify what additional data sources should be
    used to augment the data, as well as how to clean and output the data

    :param configuration_path: Path to the configuration file to load
    :returns: Dictionary of configurations
    """
    logger.info("Loading configurations: %s", configuration_path)
    with open(configuration_path, "r") as ff:
        configurations = yaml.safe_load(ff)
    return configurations["configurations"]


def trailing_twelve_month(
    series: pd.Series, index_level_name: str = "month_date", selector: Optional[pd.Series] = None
) -> pd.Series:
    """Given a time series compute and return the sum of the values from the previous 12 months.

    :param series: A pandas Series containing an index called `month_date`
    :param index_level_name: Name of the index level to use (Default: 'month_date')
    :param selector: If provided, it should be a pandas Series of same length as `series` providing
        boolean values. True indicates value in `series` should be included. False indicates
        value in `series` should be excluded.
    :returns: A pandas Series containing sum of trailing twelve month values
    """
    _series = pd.Series(data=series.values, index=series.index.get_level_values(index_level_name))
    if selector is not None:
        _series = _series.where(selector.values)
    _resampled = _series.resample("MS").asfreq().fillna(0)

    window_params = {"window": 12, "min_periods": 1}
    output_dtype = series.dtype
    _resampled_ttm = _resampled.rolling(**window_params).sum()
    series_ttm = _resampled_ttm.reindex(series.index, level=index_level_name)
    return series_ttm.astype(output_dtype)


def validate_no_duplicates(series: Union[pd.Series, pd.Index]) -> None:
    """Validate that there are no duplicates. If there is a duplicate raise an error.

    :param series: Pandas Series to check for duplicates
    """
    number_of_duplicates = series.duplicated(keep="first").sum()
    if number_of_duplicates:
        raise ValueError(
            f"Data contain duplicate values (number of duplicates: {number_of_duplicates})"
        )


def extract_columns(
    performance_df: pd.DataFrame,
    additional_data: pd.DataFrame,
    *,
    columns_to_include: List[str],
    join_on: str,
) -> pd.DataFrame:
    """Given a dataframe, extract columns of interest and ensure they're
        aligned with the `performance_df` dataframe.

    :param performance_df: Pandas dataframe to align to
    :param additional_data: A pandas dataframe containing columns to extract and align
    :param columns_to_include: The names of the columns in `additional_data`
        that should be extracted
    :param join_on: The name of the column in both `additional_data` and
        `performance_df` that should be use for alignment
    :return: A pandas dataframe containing `columns_to_include` aligned to `building_df`
    """
    logger.info("Extracting %d columns; Aligning on %s", len(columns_to_include), join_on)
    logger.debug("Columns to include: %s", columns_to_include)

    validate_no_duplicates(additional_data[join_on])

    # Clean up additional_data
    to_merge = additional_data.dropna(how="all", subset=columns_to_include)
    to_merge = to_merge.drop_duplicates(subset=[join_on])

    # Extract relevant columns for each building ID
    merged = performance_df[[join_on]].merge(to_merge, how="left", on=join_on)
    extracted_columns_df = merged[columns_to_include]

    # Set index to be same as building_df, so rows can be correctly aligned by pandas
    extracted_columns_df.index = performance_df.index
    return extracted_columns_df


def get_first_non_null_value(df: pd.DataFrame, column_name: str) -> Any:
    """Find and return the first non-null value in Pandas data frame column

    :param df: A Pandas data frame
    :param column_name: The name of the data frame to find a value from
    :returns: The first non-null value from the specified data frame column
    """
    non_null_values = df[column_name].dropna()
    if non_null_values.empty:
        raise ValueError(
            f"Could not get first non-null value from dataframe for column '{column_name}'! "
            f"No non-null values."
        )
    return non_null_values.iloc[0]


@dataclass
class Lodging:
    """A generic data class to represent a place where a guest can stay.
    This can be be a Sonder unit, Airbnb property, or a hotel/hotel data_providers.
    """

    id: str
    city: str
    performance: pd.DataFrame
    bedroom_count: Optional[int] = None


def convert_date_columns_to_pandas_datetime(raw_df: pd.DataFrame) -> pd.DataFrame:
    converted_df = raw_df.copy(deep=True)

    object_typed_columns = (col for col in converted_df.columns if converted_df[col].dtype)
    for column_name in object_typed_columns:
        if isinstance(converted_df[column_name][0], datetime.date):
            converted_df[column_name] = pd.to_datetime(converted_df[column_name])

    return converted_df
