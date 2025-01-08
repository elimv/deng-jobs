from dataclasses import dataclass

import boto3
import click
import os
import pandas as pd
from botocore.response import StreamingBody
from datetime import date, datetime, timezone
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from snowflake.connector.pandas_tools import write_pandas
from typing import Literal

from python.bluesky.move_rna_from_s3_sftp import (
    generate_destination_key as generate_oracle_rna_s3_key,
)
from python.bluesky.sync_s3_buckets import generate_target_prefix as generate_fdf_prefix


@click.command()
@click.option("--report-type", required=True, type=click.Choice(["oracle_rna", "marriott_fdf"]))
@click.option("--report-name", required=True, help="Name of report to be loaded")
@click.option(
    "--report-date",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    default=lambda: datetime.now(timezone.utc),
    help="Report date in YYYY-MM-DD format",
)
@click.option("--source-bucket", required=True, help="Source S3 bucket name")
def ingest_to_snowflake(
    report_type: str, report_name: str, report_date: datetime, source_bucket: str
):
    report_date = report_date.date()
    try:
        if _check_data_exists(report_date):
            logger.info(f"Data already exists for {report_date}. Skipping.")
            return
        file_obj = download_from_s3(report_type, source_bucket, report_name, report_date)
        report_dataframe = pd.read_csv(file_obj)
        report_dataframe_with_dates = _add_dates(report_dataframe, report_date)
        _load_to_staging_table(report_dataframe_with_dates)
        _create_target_table()
        _insert_from_staging_table()

    except Exception as e:
        logger.error(f"Failed to load feed: {str(e)}")
        raise


def _check_data_exists(report_date: datetime) -> bool:
    """Check if data already exists for the given date in Snowflake table"""
    if not _target_table_exists():
        return False

    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    report_date_string = report_date.strftime("%Y-%m-%d")
    sql = "SELECT 1 " "FROM IDENTIFIER(%s) " f"WHERE report_creation_date = '{report_date_string}'"
    snowflake_response = sonder_snowflake.ret_query(sql=sql, params=(connection_params.table))
    return len(snowflake_response) > 0


def _target_table_exists() -> bool:
    """Check if target table exists in Snowflake"""
    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    sql = "SHOW TABLES LIKE %s"
    snowflake_response = sonder_snowflake.ret_query(sql=sql, params=(connection_params.table))
    return len(snowflake_response) > 0


def _add_dates(df: pd.DataFrame, report_date: datetime) -> pd.DataFrame:
    """Add ingestion and report dates to DataFrame"""
    df["ingestion_date"] = datetime.now(timezone.utc)
    df["report_creation_date"] = report_date
    return df


def _load_to_staging_table(df: pd.DataFrame) -> None:
    """Load DataFrame to Snowflake staging table"""
    conn = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    write_pandas(
        df=df,
        conn=conn.ctx,
        database=connection_params.database,
        schema=connection_params.schema,
        table_name=connection_params.staging_table,
        auto_create_table=True,
        overwrite=True,
        use_logical_type=True,
        quote_identifiers=False,
    )


def _create_target_table() -> None:
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = _get_sonder_snowflake()
    create_target_table_sql = (
        "CREATE TABLE IF NOT EXISTS IDENTIFIER(%s) LIKE IDENTIFIER(%s) COPY GRANTS"
    )
    sonder_snowflake.execute(
        create_target_table_sql,
        sql_params=(connection_params.table, connection_params.staging_table),
    )


def _insert_from_staging_table() -> None:
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = _get_sonder_snowflake()
    insert_from_staging_table_sql = (
        "INSERT INTO IDENTIFIER(%s) SELECT * FROM IDENTIFIER(%s) WHERE "
        "report_creation_date not in (SELECT report_creation_date FROM IDENTIFIER(%s))"
    )
    sonder_snowflake.execute(
        insert_from_staging_table_sql,
        sql_params=(
            connection_params.table,
            connection_params.staging_table,
            connection_params.table,
        ),
    )


def _get_dwh_connection_params():
    @dataclass
    class MarriottDWHConnectionParams:
        user: str
        password: str
        warehouse: str
        account: str
        role: str
        database: str
        schema: str
        table: str
        staging_table: str

    return MarriottDWHConnectionParams(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        table=os.environ["SNOWFLAKE_TABLE"],
        staging_table=f"{os.environ['SNOWFLAKE_TABLE']}_STAGING",
    )


def _get_sonder_snowflake():
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = SonderSnowflake(
        user=connection_params.user,
        password=connection_params.password,
        warehouse=connection_params.warehouse,
        account=connection_params.account,
        role=connection_params.role,
        database=connection_params.database,
        schema=connection_params.schema,
    )
    return sonder_snowflake


def download_from_s3(
    report_type: str, bucket: str, report_name: str, report_date: str
) -> StreamingBody:
    s3_client = _get_s3_client()
    s3_key = get_report_s3_key(report_type, report_name, report_date)
    try:
        response = s3_client.get_object(Bucket=bucket, Key=s3_key)
        report_object = response["Body"]

    except Exception as e:
        logger.error(f"Failed to download file from S3: {str(e)}")
        raise

    return report_object


def get_report_s3_key(
    report_type: Literal["oracle_rna", "marriott_fdf"], report_name: str, report_date: date
) -> str:
    if report_type == "oracle_rna":
        s3_key = generate_oracle_rna_s3_key(report_name, report_date)
    elif report_type == "marriott_fdf":
        prefix = generate_fdf_prefix(report_name, report_date)
        s3_key = f"{prefix}/{report_name}_{report_date.strftime('%Y%m%d')}.csv"
    return s3_key


@lru_cache()
def _get_s3_client():
    s3_client = boto3.client("s3")
    return s3_client


if __name__ == "__main__":
    ingest_to_snowflake()
