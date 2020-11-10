import click
import os
from botocore.credentials import ReadOnlyCredentials
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from textwrap import dedent

from python.iadb.constants import Constants
from python.iadb.queries import get_query
from python.iadb.utils import S3Location, get_sonder_snowflake_connection

ROLE_GRANTS = {
    "data": ["delete", "insert", "rebuild", "references", "select", "truncate", "update"],
    "dwh_writeread": ["delete", "insert", "references", "select", "truncate", "update"],
    "engineering": ["select"],
    "ia_forecasting": ["select"],
    "investment_analysis": ["select"],
    "readonly_general": ["select"],
}


def get_source() -> S3Location:
    """Get the location of the source file from S3 (i.e. the augmented data)
    The source is a CSV file of Sonder building-bed-sleep-level performance
    augmented with third-party data and other building features.
    """
    source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_combined_building_with_features_s3_key,
    )
    return source


def _create_and_set_up_new_table(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    _create_table(sonder_snowflake, table_name)
    _transfer_table_ownership_to_sysadmin(sonder_snowflake, table_name)
    _grant_table_permissions_to_roles(sonder_snowflake, table_name)


def _create_table(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    create_table_sql = get_query(
        "create sonder forecasting table",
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


def _transfer_table_ownership_to_sysadmin(
    sonder_snowflake: SonderSnowflake, table_name: str
) -> None:
    grant_table_ownership_sql = get_query(
        "grant table ownership to sysadmin",
        table=table_name,
        database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
    )
    sonder_snowflake.execute(grant_table_ownership_sql)


def _drop_old_table(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    drop_table_sql = get_query(
        "drop table", table=table_name, database=os.environ["INVESTMENT_ANALYSIS_DATABASE"]
    )
    sonder_snowflake.execute(drop_table_sql)


def _swap_tables(sonder_snowflake: SonderSnowflake, table_name: str) -> None:
    swap_tables_sql = get_query(
        "swap sonder performance tables",
        table=table_name,
        database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
    )
    sonder_snowflake.execute(swap_tables_sql)


def _create_view(sonder_snowflake: SonderSnowflake, table_name: str):
    create_view_sql = get_query(
        "create sonder performance view", database=os.environ["INVESTMENT_ANALYSIS_DATABASE"]
    )
    sonder_snowflake.execute(create_view_sql)


@click.command()
def main():
    source = get_source()
    table_name = "updated_sonder_forecasting"

    sonder_snowflake = get_sonder_snowflake_connection(role="DATA")
    try:
        _create_and_set_up_new_table(sonder_snowflake, table_name=table_name)
        _upload_s3_csv_to_snowflake(sonder_snowflake, source, table_name=table_name)
        _swap_tables(sonder_snowflake, table_name=table_name)
        _create_view(sonder_snowflake, table_name=table_name)
    finally:
        _drop_old_table(sonder_snowflake, table_name=table_name)
        sonder_snowflake.close()


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_hook = AwsHook()
    aws_credentials = aws_hook.get_credentials(region_name="us-east-1")
    return aws_credentials


def _upload_s3_csv_to_snowflake(
    sonder_snowflake: SonderSnowflake, source: S3Location, table_name: str
) -> None:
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


if __name__ == "__main__":
    main()
