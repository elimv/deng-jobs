import click
import io
import pandas as pd
from botocore.response import StreamingBody
from datetime import date, datetime, timezone
from dengbase.logger import logger
from pathlib import Path
from snowflake.connector.pandas_tools import write_pandas
from typing import Literal

from python.bluesky import (
    MARRIOTT_FDF_DESTINATION_PREFIX,
    MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
    ORACLE_RNA_DESTINATION_PREFIX,
    get_s3_client,
)
from python.bluesky.errors import IngestionException
from python.bluesky.models.bluesky_report import BlueSkyReportConfig
from python.bluesky.tagging.s3_tagging import S3ObjectTagger
from python.bluesky.utils.snowflake import get_sonder_snowflake

report_prefixes = {
    "oracle_rna": ORACLE_RNA_DESTINATION_PREFIX,
    "marriott_fdf": MARRIOTT_FDF_DESTINATION_PREFIX,
    "marriott_supplementary": MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
}


@click.command()
@click.option(
    "--report-name",
    required=True,
    help="The filename of the report to be ingested, without the extension",
    callback=lambda ctx, param, value: value.lower(),
)
@click.option(
    "--report-type",
    required=True,
    type=click.Choice(["oracle_rna", "marriott_fdf", "marriott_supplementary"]),
    help="The type of report to be ingested",
)
@click.option(
    "--report-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"]),
    default=lambda: datetime.now(timezone.utc),
    help="Report date in YYYY-MM-DD format",
    callback=lambda ctx, param, value: value.date(),
)
@click.option(
    "--environment",
    required=True,
    type=click.Choice(["development", "staging", "production"]),
    help="Environment to ingest data to",
)
def ingest_to_snowflake(
    report_name: str,
    report_type: Literal["oracle_rna", "marriott_fdf", "marriott_supplementary"],
    report_date: date,
    environment: Literal["development", "staging", "production"],
):
    report_config = BlueSkyReportConfig.from_yaml(report_name, report_type, environment)

    s3_key = _get_report_s3_key(
        report_config.type,
        report_name,
        report_date,
        report_config.source_bucket,
    )
    file_obj = _download_from_s3(bucket=report_config.source_bucket, key=s3_key)
    file_suffix = Path(s3_key).suffix.lower().replace(".", "")
    report_dataframe = _generate_dataframe(file_suffix, file_obj, report_config)

    s3_object_tagger = S3ObjectTagger(
        s3_client=get_s3_client(),
        bucket=report_config.source_bucket,
        key=s3_key,
    )

    try:
        logger.info("Applying column mappings...")
        report_dataframe = _rename_columns(report_dataframe, report_config)

        logger.info("Adding ingestion metadata...")
        report_dataframe_with_dates = _add_dates(report_dataframe, report_date)

        logger.info("Loading data to staging table...")
        _load_to_staging_table(report_dataframe_with_dates, report_config)

        target_table_fqn = report_config.target_table_fqn
        staging_table_fqn = report_config.staging_table_fqn

        logger.info("Preparing target table structure...")
        _create_target_table(target_table_fqn, staging_table_fqn)
        _add_new_columns_to_target(target_table_fqn, staging_table_fqn)

        logger.info("Merging data from staging to target table...")
        report_columns = [column for column in report_dataframe_with_dates.columns]
        _insert_from_staging_table(target_table_fqn, staging_table_fqn, report_date, report_columns)

        logger.info("Cleaning up staging table...")
        _drop_staging_table(staging_table_fqn)

        s3_object_tagger.tag_ingestion_success()
        logger.info(f"Successfully ingested {report_name} to {target_table_fqn}")

    except Exception as e:
        s3_object_tagger.tag_ingestion_failure(reason="IngestionError")
        logger.error(f"Ingestion failed: {str(e)}")
        raise


def _rename_columns(
    report_dataframe: pd.DataFrame, report_config: BlueSkyReportConfig
) -> pd.DataFrame:
    """Apply column mappings to DataFrame using target_name from column definitions"""
    column_mappings = {}

    for column in report_config.columns:
        if column.target_name:
            column_mappings[column.name] = column.target_name

    if not column_mappings:
        logger.info("No column mappings found, returning original DataFrame")
        return report_dataframe

    uppercase_dict = {
        key.upper(): value.upper() if isinstance(value, str) else value
        for key, value in column_mappings.items()
    }
    logger.info("Applying column mappings to DataFrame")
    return report_dataframe.rename(columns=uppercase_dict)


def _add_dates(df: pd.DataFrame, report_date: date) -> pd.DataFrame:
    """Add ingestion and report dates to DataFrame"""
    logger.info("Adding ingestion and report dates to DataFrame")
    df["ingestion_date"] = datetime.now(timezone.utc)
    df["report_creation_date"] = report_date
    return df


def _load_to_staging_table(df: pd.DataFrame, report_config: BlueSkyReportConfig) -> None:
    """Load DataFrame to Snowflake staging table"""
    logger.info("Loading DataFrame to Snowflake staging table")
    conn = get_sonder_snowflake()
    database = report_config.target_database
    schema = report_config.destination.database_schema
    staging_table = report_config.staging_table_name
    write_pandas(
        df=df,
        conn=conn.ctx,
        database=database,
        schema=schema,
        table_name=staging_table,
        auto_create_table=True,
        overwrite=True,
        use_logical_type=True,
        quote_identifiers=False,
    )
    logger.info("DataFrame loaded to Snowflake staging table")


def _create_target_table(target_table_fqn: str, staging_table_fqn: str) -> None:
    """Create target table in Snowflake if it does not exist"""
    logger.info("Creating target table in Snowflake, if one doesn't exist.")
    sonder_snowflake = get_sonder_snowflake()
    create_target_table_sql = (
        "CREATE TABLE IF NOT EXISTS IDENTIFIER(%s) LIKE IDENTIFIER(%s) COPY GRANTS"
    )
    sonder_snowflake.execute(
        create_target_table_sql,
        sql_params=(target_table_fqn, staging_table_fqn),
    )


def _insert_from_staging_table(
    target_table_fqn: str, staging_table_fqn: str, report_creation_date: date, columns: list[str]
) -> None:
    """
    Deletes data for current report_creation_date
    and inserts data from staging table to target table
    """
    logger.info(f"Inserting/overwriting  data from {staging_table_fqn} to {target_table_fqn}")
    sonder_snowflake = get_sonder_snowflake()
    # Create the column list string directly in the SQL to avoid parameter substitution issues
    columns_str = ", ".join(columns)
    delete_insert_transaction = (
        "BEGIN TRANSACTION;\n"
        "DELETE FROM IDENTIFIER(%s) WHERE report_creation_date = %s;\n"
        f"INSERT INTO IDENTIFIER(%s) ({columns_str}) SELECT {columns_str} FROM IDENTIFIER(%s);\n"
        "COMMIT;"
    )
    params = (
        target_table_fqn,
        report_creation_date,
        target_table_fqn,
        staging_table_fqn,
    )
    logger.info(f"Executing SQL: {delete_insert_transaction} with params: {params}")
    sonder_snowflake.cs.execute(
        command=delete_insert_transaction,
        params=params,
        num_statements=4,
    )
    logger.info(f"Data merged from {staging_table_fqn} to {target_table_fqn}")


def _drop_staging_table(staging_table_fqn: str) -> None:
    """Drop staging table in Snowflake"""
    logger.info(f"Dropping staging table {staging_table_fqn}")
    sonder_snowflake = get_sonder_snowflake()
    drop_staging_table_sql = "DROP TABLE IDENTIFIER(%s)"
    sonder_snowflake.execute(drop_staging_table_sql, sql_params=(staging_table_fqn,))
    logger.info(f"Dropped staging table {staging_table_fqn}")


def _get_table_schema(table_fqn: str) -> dict[str, str]:
    """Get table schema as dict of column_name: data_type"""
    sonder_snowflake = get_sonder_snowflake()
    sql = "DESCRIBE TABLE IDENTIFIER(%s)"
    try:
        result = sonder_snowflake.ret_query(sql=sql, params=(table_fqn,))
        return {row["name"].upper(): row["type"] for row in result}
    except Exception:
        return {}


def _add_new_columns_to_target(target_table_fqn: str, staging_table_fqn: str) -> None:
    """Add new columns from staging table to target table"""
    logger.info(f"Checking for new columns to add to target table: {target_table_fqn}")
    staging_schema = _get_table_schema(staging_table_fqn)
    target_schema = _get_table_schema(target_table_fqn)

    staging_columns = set(staging_schema.keys())
    target_columns = set(target_schema.keys())
    columns_to_add = list(staging_columns - target_columns)

    if not columns_to_add:
        logger.info("No new columns to add to target table. Skipping.")
        return

    sonder_snowflake = get_sonder_snowflake()
    logger.info(f"Adding new columns to target table: {columns_to_add}")

    for column in columns_to_add:
        column_type = staging_schema[column]
        alter_sql = f"ALTER TABLE IDENTIFIER(%s) ADD COLUMN {column} {column_type}"
        sonder_snowflake.execute(alter_sql, sql_params=(target_table_fqn,))


def _download_from_s3(bucket: str, key: str) -> StreamingBody:
    logger.info(f"Downloading '{key}' from bucket '{bucket}'")
    s3_client = get_s3_client()

    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        report_object = response["Body"]
        logger.info(f"Downloaded '{key}' from bucket '{bucket}'")
    except Exception as e:
        logger.error(f"Failed to download file from S3: {str(e)}")
        raise

    return report_object


def _get_report_s3_key(
    report_type: Literal["oracle_rna", "marriott_fdf", "marriott_supplementary"],
    report_name: str,
    report_date: date,
    bucket: str,
) -> str:
    if report_type in ["oracle_rna", "marriott_supplementary", "marriott_fdf"]:
        s3_key = _get_s3_key(report_type, report_name, report_date, bucket)
        if s3_key is None:
            raise IngestionException(f"Report '{report_name}' for {report_date} not found in S3")
    else:
        raise ValueError(f"Unsupported report type: {report_type}")
    return s3_key


def _get_s3_key(report_type: str, report_name: str, report_date: date, bucket: str) -> str | None:
    s3_prefix = f"{report_prefixes[report_type]}/{report_name}/{report_date.strftime('%Y-%m-%d')}"
    s3_client = get_s3_client()
    paginator = s3_client.get_paginator("list_objects_v2")
    response_iterator = paginator.paginate(Bucket=bucket, Prefix=s3_prefix)
    for response in response_iterator:
        if "Contents" in response:
            for obj in response["Contents"]:
                return obj["Key"]
    return None


def _get_dtypes(report_config: BlueSkyReportConfig) -> dict[str, str]:
    dtype_dict = {}
    for column in report_config.columns:
        column_type = column.type.lower()

        pandas_type = None
        if column_type == "varchar":
            pandas_type = "string"
        elif column_type == "float":
            pandas_type = "float64"
        elif column_type == "number":
            pandas_type = "Int64"

        if pandas_type:
            dtype_dict[column.name.lower()] = pandas_type
            dtype_dict[column.name.upper()] = pandas_type

    return dtype_dict


def _get_date_columns(report_config: BlueSkyReportConfig) -> set[str]:
    """Get set of date column names (case-insensitive matching)"""
    date_columns = set()
    for column in report_config.columns:
        if column.type.lower() == "date":
            date_columns.add(column.name.upper())
    return date_columns


def _generate_dataframe(
    file_suffix: str, file_obj: StreamingBody, report_config: BlueSkyReportConfig
) -> pd.DataFrame:
    buffered_obj = io.BytesIO(file_obj.read())
    logger.info("Generating DataFrame from file with schema-defined data types")

    dtype_dict = _get_dtypes(report_config)
    date_columns = _get_date_columns(report_config)

    suffix_handlers = {
        "csv": lambda obj: pd.read_csv(obj, dtype=dtype_dict),
        "xlsx": lambda obj: pd.read_excel(obj, dtype=dtype_dict),
        "txt": lambda obj: pd.read_csv(obj, sep="|", dtype=dtype_dict),
    }

    handler = suffix_handlers[file_suffix]

    try:
        dataframe = handler(buffered_obj)
    except (ValueError, TypeError) as e:
        logger.error(f"Failed to parse file with specified data types: {str(e)}")
        raise ValueError(f"Data type conversion failed: {str(e)}")

    dataframe.columns = dataframe.columns.str.upper()

    for column in date_columns:
        try:
            dataframe[column] = pd.to_datetime(dataframe[column])
        except (ValueError, TypeError) as e:
            logger.error(f"Failed to convert column '{column}' to datetime: {str(e)}")
            raise ValueError(f"Date conversion failed for column '{column}': {str(e)}")

    logger.info(
        f"Successfully created DataFrame with {len(dataframe)} rows "
        f"and {len(dataframe.columns)} columns"
    )
    return dataframe


if __name__ == "__main__":
    ingest_to_snowflake()
