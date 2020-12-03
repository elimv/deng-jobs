import datetime
import io
import os
import pandas as pd
import yaml
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, NamedTuple, Optional, Union


class S3Location(NamedTuple):
    bucket: str
    key: str


def pull_from_s3(source: S3Location) -> pd.DataFrame:
    buffer = io.BytesIO()
    s3 = S3Hook()
    s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

    # Rewind the buffer and read the contents
    buffer.seek(0)
    df = pd.read_csv(buffer, encoding="utf-8")
    return df


def push_to_s3(prepared_units_df: pd.DataFrame, destination: S3Location):
    csv_string = prepared_units_df.to_csv(index=False)
    s3 = S3Hook()
    s3.load_string(
        csv_string,
        key=destination.key,
        bucket_name=destination.bucket,
        replace=True,
    )


def get_sonder_snowflake_connection(schema: str = "IA_FORECASTING") -> SonderSnowflake:
    """Return an active connection to the Sonder Snowflake database. The details of the connection
    are read from environment variables:
    - SNOWFLAKE_USER
    - SNOWFLAKE_PASSWORD
    - SNOWFLAKE_ACCOUNT
    - SNOWFLAKE_DATABASE
    - SNOWFLAKE_WAREHOUSE
    - SNOWFLAKE_ROLE

    :param schema: The schema to connect to. This is required for creating views in a specific schema
        (Default: IA_FORECASTING)
    """
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        database=os.environ["SNOWFLAKE_DATABASE"],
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
    series_ttm[series.isna()] = None
    return series_ttm.astype(output_dtype)
