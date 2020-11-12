import datetime
import io
import os
import pandas as pd
import yaml
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, NamedTuple, Union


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


def get_sonder_snowflake_connection(
    schema="IA_FORECASTING", warehouse="DATA_ETL", role="PROD_READONLY"
) -> SonderSnowflake:
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        warehouse=warehouse,
        role=role,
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
