import pandas as pd
import typing
from dengbase.logger import logger
from pathlib import Path
from typing import List, Optional, Union

from python.iadb.utils import S3Location, buffer_from_local_file, buffer_from_s3


def load_dataframe(
    csv_location: Union[str, Path, S3Location], columns_to_use: Optional[List[str]] = None
) -> pd.DataFrame:
    """Read CSV data from file and convert columns appropriately.

    :param csv_location: Path (local or on S3) to the CSV file to read
    :param columns_to_use: A list of column names to load. (Default: use all columns)
    :return: A pandas dataframe
    """
    logger.info("Loading CSV data file: %s", csv_location)
    performance_df = _load_csv_file(csv_location, columns_to_use)
    return performance_df


def _load_csv_file(
    csv_location: Union[str, Path, S3Location], columns_to_include: Optional[List[str]] = None
):
    csv_data = _get_csv_buffer(csv_location)
    performance_df = pd.read_csv(csv_data, parse_dates=["reporting_month"])

    if columns_to_include is not None:
        performance_df = _add_missing_columns(performance_df, columns_to_include)
        performance_df = _select_columns(performance_df, columns_to_include)

    return performance_df


def _get_csv_buffer(csv_location: Union[str, Path, S3Location]) -> typing.IO:
    if isinstance(csv_location, S3Location):
        logger.info(
            "Reading remote data file from S3: bucket=%s; key=%s",
            csv_location.bucket,
            csv_location.key,
        )
        csv_data = buffer_from_s3(csv_location)
    else:
        csv_data = buffer_from_local_file(csv_location)
    return csv_data


def _add_missing_columns(performance_df: pd.DataFrame, columns_to_include: List[str]):
    performance_df = performance_df.copy(deep=True)
    columns_not_present = set(columns_to_include).difference(performance_df.columns)
    for name in columns_not_present:
        performance_df[name] = None
    return performance_df


def _select_columns(performance_df: pd.DataFrame, columns_to_include: List[str]):
    performance_df = performance_df[columns_to_include]
    return performance_df
