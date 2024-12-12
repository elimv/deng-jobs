from dataclasses import dataclass

import boto3
import click
import os
import pandas as pd
import tempfile
from botocore.response import StreamingBody
from datetime import datetime
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from functools import lru_cache
from pathlib import Path
from snowflake.connector.pandas_tools import write_pandas


@click.command()
@click.option("--feed-name", required=True, help="Name of feed to be loaded")
@click.option(
    "--date",
    type=click.DateTime(),
    default=lambda: datetime.now(),
    help="Report date in YYYY-MM-DD format",
)
@click.option("--bucket", required=True, help="Source S3 bucket name")
@click.option("--table-name", required=True, help="Target Snowflake table name")
def load_feed(feed_name: str, date: datetime, bucket: str, table_name: str):
    """
    Load Marriott feed data from S3 to Snowflake.
    Handles idempotency by checking if data already exists for the given date.
    """

    try:
        date_str = date.strftime("%Y%m%d")
        if check_data_exists(date_str):
            logger.info(
                f"Data already exists for {date.strftime('%Y-%m-%d')} in {table_name}. Skipping."
            )
            return

        file_obj = download_from_s3(bucket, feed_name, date_str)
        report_dataframe = pd.read_csv(file_obj)
        report_dataframe_with_dates = _add_dates(report_dataframe, date)
        _load_to_staging_table(report_dataframe_with_dates)
        _create_target_table()
        _insert_from_staging_table()

    except Exception as e:
        logger.error(f"Failed to load feed: {str(e)}")
        raise


def check_data_exists(report_date: datetime) -> bool:
    """Check if data already exists for the given date in Snowflake table"""

    sonder_snowflake = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()

    sql = """
        SELECT 1 
        FROM IDENTIFIER(%s)} 
        WHERE DATE(report_date) = IDENTIFIER(%s)
    """

    snowflake_response = sonder_snowflake.ret_query(
        sql=sql, params=(connection_params.table, report_date)
    )
    return len(snowflake_response) > 0


def _add_dates(df: pd.DataFrame, report_date: datetime) -> pd.DataFrame:
    """Add ingestion and report dates to DataFrame"""
    df["ingestion_date"] = datetime.now()
    df["report_date"] = report_date
    return df


def _load_to_staging_table(df: pd.DataFrame) -> None:
    """Load DataFrame to Snowflake staging table"""
    conn = _get_sonder_snowflake()
    connection_params = _get_dwh_connection_params()
    write_pandas(
        df=df,
        conn=conn,
        database=connection_params.database,
        schema=connection_params.schema,
        table=connection_params.staging_table,
        auto_create_table=True,
        overwrite=True,
    )


def _create_target_table() -> None:
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = _get_sonder_snowflake()
    create_target_table_sql = (
        "CREATE OR REPLACE TABLE IDENTIFIER(%s) LIKE IDENTIFIER(%s) COPY GRANTS"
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
        "report_date not in (SELECT report_date FROM IDENTIFIER(%s))"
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


def download_from_s3(bucket: str, feed_name: str, date_str: str) -> StreamingBody:
    s3_client = _get_s3_client()
    key = f"raw/marriott/{feed_name}/{date_str}/{feed_name}_{date_str}.csv"

    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        report_object = response["Body"]

    except Exception as e:
        logger.error(f"Failed to download file from S3: {str(e)}")
        raise

    return report_object


@lru_cache()
def _get_s3_client():
    s3_client = boto3.client("s3")
    return s3_client


def load_to_snowflake(conn, file_path: Path, table_name: str, report_date: datetime):
    """Load CSV data to Snowflake with additional date columns"""
    df = pd.read_csv(file_path)

    # Add ingestion and report creation dates
    df["ingestion_date"] = datetime.now()
    df["report_date"] = report_date

    # Create temporary stage for file upload
    stage_name = f"TEMP_STAGE_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    cursor = conn.cursor()

    try:
        # Create temporary stage
        cursor.execute(f"CREATE TEMPORARY STAGE {stage_name}")

        # Write DataFrame to CSV with dates included
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp_file:
            enriched_path = Path(tmp_file.name)
            df.to_csv(enriched_path, index=False)

        # Put file in stage
        cursor.execute(f"PUT file://{enriched_path} @{stage_name}")

        # Copy into table
        cursor.execute(
            f"""
            COPY INTO {table_name}
            FROM @{stage_name}
            FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1)
        """
        )

        logger.info(f"Successfully loaded data into {table_name}")

    finally:
        # Cleanup
        cursor.execute(f"DROP STAGE IF EXISTS {stage_name}")
        cursor.close()
        if enriched_path.exists():
            enriched_path.unlink()


if __name__ == "__main__":
    load_feed()
