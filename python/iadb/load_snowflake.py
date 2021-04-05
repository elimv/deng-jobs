import os
import re
from botocore.credentials import ReadOnlyCredentials
from dengbase.aws.aws_hook import AwsHook
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from snowflake.connector import ProgrammingError

from python.iadb.queries import get_query
from python.iadb.utils import S3Location

ROLE_GRANTS = {
    "data": ["delete", "insert", "rebuild", "references", "select", "truncate", "update"],
    "dwh_writeread": ["delete", "insert", "references", "select", "truncate", "update"],
    "engineering": ["select"],
    "ia_forecasting": ["select"],
    "investment_analysis": ["select"],
    "readonly_general": ["select"],
}


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_hook = AwsHook()
    aws_credentials = aws_hook.get_credentials(region_name="us-east-1")
    return aws_credentials


def upload_s3_csv_to_snowflake(
    sonder_snowflake: SonderSnowflake, source: S3Location, table_name: str
) -> None:
    logger.info("Uploading CSV from S3 to Snowflake: bucket=%s; key=%s", source.bucket, source.key)
    aws_credentials = get_aws_credentials()
    table_schema = {
        "database": os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        "schema": "ia_forecasting",
        "tablename": table_name,
    }

    sonder_snowflake.load_csv_from_s3(
        table_schema=table_schema,
        s3_bucket=source.bucket,
        s3_key=source.key,
        aws_key_id=aws_credentials.access_key,
        aws_secret_key=aws_credentials.secret_key,
        aws_session_token=aws_credentials.token,
    )


def create_and_set_up_new_table(
    sonder_snowflake: SonderSnowflake, table_name: str, create_table_query_name: str
) -> None:
    _create_table(sonder_snowflake, table_name, create_table_query_name)
    _transfer_table_ownership(sonder_snowflake, table_name)
    _grant_table_permissions_to_roles(sonder_snowflake, table_name)


def _create_table(
    sonder_snowflake: SonderSnowflake, table_name: str, create_table_query_name: str
) -> None:
    create_table_sql = get_query(
        create_table_query_name,
        table=table_name,
        database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
    )
    sonder_snowflake.execute(create_table_sql)


def _grant_table_permissions_to_roles(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    for role, grants in ROLE_GRANTS.items():
        for grant in grants:
            grant_permissions_sql = get_query(
                "grant table permissions to role",
                table=table_name,
                grant=grant,
                role=role,
                database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
            )
            sonder_snowflake.execute(grant_permissions_sql)


def _transfer_table_ownership(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    grant_table_ownership_sql = get_query(
        "grant table ownership to role",
        table=table_name,
        database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        role=os.environ["SNOWFLAKE_ROLE"],
    )
    sonder_snowflake.execute(grant_table_ownership_sql)


def drop_old_table(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    drop_table_sql = get_query(
        "drop table", table=table_name, database=os.environ["INVESTMENT_ANALYSIS_DATABASE"]
    )
    sonder_snowflake.execute(drop_table_sql)


def swap_tables(
    sonder_snowflake: SonderSnowflake, source_table_name: str, destination_table_name: str
) -> None:
    try:
        swap_tables_sql = get_query(
            "swap tables",
            destination_table=destination_table_name,
            source_table=source_table_name,
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        )
        sonder_snowflake.execute(swap_tables_sql)
    except ProgrammingError as exc:
        if not re.search(r"Table '.*' does not exist or not authorized\.", exc.msg):
            raise
        rename_table_sql = get_query(
            "rename table",
            new_table_name=destination_table_name,
            old_table_name=source_table_name,
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        )
        sonder_snowflake.execute(rename_table_sql)


def create_view(sonder_snowflake: SonderSnowflake, create_view_query_name: str):
    create_view_sql = get_query(
        create_view_query_name, database=os.environ["INVESTMENT_ANALYSIS_DATABASE"]
    )
    sonder_snowflake.execute(create_view_sql)
