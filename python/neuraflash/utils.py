import os
from dengbase.sonder_snowflake import SonderSnowflake
from snowflake.connector import DictCursor

DATABASE_NAME_BY_ENVIRONMENT = {
    "production": "SALESFORCE_MIGRATION",
    "staging": "SALESFORCE_MIGRATION_STAGE",
    "development": "SALESFORCE_MIGRATION_DEV",
}
S3_KEY_PREFIX_BY_ENVIRONMENT = {
    "production": "prod",
    "staging": "stage",
    "development": "dev",
}
VALID_ENVIRONMENT_NAMES = list(DATABASE_NAME_BY_ENVIRONMENT.keys())
S3_BUCKET_NAME = "sonder-pipedrive-to-salesforce-migration"
FILE_TABLE_NAME = "FILE_EXTRACTED_S3"


def resolve_full_table_name(environment: str, table: str) -> str:
    database = DATABASE_NAME_BY_ENVIRONMENT[environment]
    return f"{database}.PIPEDRIVE_UTILS.{table}"


def get_sonder_snowflake_connection(role: str = "DATA", warehouse: str = "DATA") -> SonderSnowflake:
    """Return an active connection to the Sonder Snowflake database. The details of the connection
    are read from environment variables:
    - SNOWFLAKE_USER
    - SNOWFLAKE_PASSWORD
    - SNOWFLAKE_ACCOUNT
    :param role: The Snowflake role to use (Default: DATA)
    :param warehouse: The name of the warehouse to use (Default: DATA)
    :return: A SonderSnowflake object
    """
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=warehouse,
        role=role,
    )

    cursor = sonder_snowflake.ctx.cursor(DictCursor)
    return sonder_snowflake, cursor
