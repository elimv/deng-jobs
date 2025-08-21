import pandas as pd
from datetime import date
from dengbase.logger import logger

from python.bluesky.models.bluesky_report import BlueSkyReportConfig
from python.bluesky.utils.snowflake import get_sonder_snowflake
from python.bluesky.validation.validation_result import (
    BlueSkyIngestionValidationResult,
    ValidationStatus,
)


def does_data_already_exist(report_date: date, report_config: BlueSkyReportConfig) -> bool:
    """Check if data already exists for the given date in Snowflake table"""
    if not _target_table_exists(report_config):
        return False

    sonder_snowflake = get_sonder_snowflake()
    report_date_string = report_date.strftime("%Y-%m-%d")
    sql = "SELECT 1 FROM IDENTIFIER(%s) WHERE report_creation_date = %s LIMIT 1"
    target_table_fqn = report_config.target_table_fqn
    snowflake_response = sonder_snowflake.ret_query(
        sql=sql, params=(target_table_fqn, report_date_string)
    )
    return len(snowflake_response) > 0


def _target_table_exists(report_config: BlueSkyReportConfig) -> bool:
    """Check if target table exists in Snowflake"""
    sonder_snowflake = get_sonder_snowflake()
    target_schema_fqn = report_config.target_schema_fqn
    target_table = report_config.destination.table
    sql = "SHOW TABLES LIKE %s IN SCHEMA IDENTIFIER(%s)"
    snowflake_response = sonder_snowflake.ret_query(
        sql=sql, params=(target_table, target_schema_fqn)
    )
    return len(snowflake_response) > 0


def validate_column_names_match(
    df: pd.DataFrame, report_config: BlueSkyReportConfig
) -> BlueSkyIngestionValidationResult:
    """Validate DataFrame column names match the report configuration"""
    logger.info("Validating DataFrame column names")
    expected_columns = set([column.name.lower() for column in report_config.columns])
    actual_columns = set([str(column).lower() for column in df.columns])
    missing_columns = expected_columns - actual_columns
    unexpected_columns = actual_columns - expected_columns
    if missing_columns or unexpected_columns:
        logger.error("DataFrame column names do not match the report configuration!")
        return BlueSkyIngestionValidationResult(
            status=ValidationStatus.FAILURE,
            reason="ReportSchemaMismatch",
            description="DataFrame column names do not match the report configuration. "
            f"Unexpected columns: {unexpected_columns}"
            f"Missing columns: {missing_columns}",
        )
    else:
        return BlueSkyIngestionValidationResult(ValidationStatus.SUCCESS)
