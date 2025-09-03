import click
from datetime import date, datetime, timezone
from dengbase.logger import logger
from typing import Literal

from python.bluesky.errors import CompositeValidationError, FileValidationError
from python.bluesky.ingest_to_snowflake import _download_from_s3, _get_report_s3_key
from python.bluesky.models.bluesky_report import BlueSkyReportConfig
from python.bluesky.validation import (
    check_data_overwrite_status,
    validate_column_headers_match,
    validate_csv_format,
    validate_file_extension_allowed,
    validate_file_not_empty,
)


@click.command()
@click.option(
    "--report-name",
    required=True,
    help="The filename of the report to be validated, without the extension",
    callback=lambda ctx, param, value: value.lower(),
)
@click.option(
    "--report-type",
    required=True,
    type=click.Choice(["oracle_rna", "marriott_fdf", "marriott_supplementary"]),
    help="The type of report to be validated",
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
    help="Environment to validate against",
)
def validate_file_pre_ingestion(
    report_name: str,
    report_type: Literal["oracle_rna", "marriott_fdf", "marriott_supplementary"],
    report_date: date,
    environment: Literal["development", "staging", "production"],
):
    logger.info(
        f"Starting pre-ingestion validation for {report_name} ({report_type}) on {report_date}"
    )

    report_config = BlueSkyReportConfig.from_yaml(report_name, report_type, environment)
    logger.info(f"Loaded configuration for {report_config.target_table_fqn}")

    s3_key = _get_report_s3_key(
        report_config.type,
        report_name,
        report_date,
        report_config.source_bucket,
    )
    logger.info(f"Found file at s3://{report_config.source_bucket}/{s3_key}")

    try:
        _run_comprehensive_validation(s3_key, report_config, report_date)
        logger.info(f"All pre-ingestion validations PASSED for {report_name}")

    except FileValidationError as e:
        logger.error(f"Pre-ingestion validation FAILED: {str(e)}")
        raise

    except Exception as e:
        logger.error(f"Unexpected error during validation: {str(e)}")
        raise


def _run_comprehensive_validation(
    s3_key: str, report_config: BlueSkyReportConfig, report_date: date
) -> None:
    logger.info("Downloading file once for all content validations...")
    file_obj = _download_from_s3(bucket=report_config.source_bucket, key=s3_key)
    file_content = file_obj.read()

    validation_errors = []

    logger.info("Step 1: Validating file extension...")
    try:
        validate_file_extension_allowed(s3_key)
    except FileValidationError as e:
        validation_errors.append(e)
        logger.error(f"File extension validation failed: {str(e)}")

    logger.info("Step 2: Validating file is not empty...")
    try:
        validate_file_not_empty(file_content, s3_key)
    except FileValidationError as e:
        validation_errors.append(e)
        logger.error(f"Empty file validation failed: {str(e)}")

    file_extension = s3_key.split(".")[-1].lower()
    if file_extension in ["csv", "txt"]:
        logger.info("Step 3: Validating CSV format...")
        try:
            validate_csv_format(file_content, s3_key)
        except FileValidationError as e:
            validation_errors.append(e)
            logger.error(f"CSV format validation failed: {str(e)}")
    else:
        logger.info("Step 3: Skipping CSV format validation (not a CSV or TXT file)")

    logger.info("Step 4: Validating column headers match schema...")
    try:
        validate_column_headers_match(file_content, s3_key, report_config)
    except FileValidationError as e:
        validation_errors.append(e)
        logger.error(f"Header validation failed: {str(e)}")

    logger.info("Step 5: Checking data overwrite status...")
    check_data_overwrite_status(report_date, report_config)

    if validation_errors:
        if len(validation_errors) == 1:
            raise validation_errors[0]
        else:
            raise CompositeValidationError(validation_errors)


if __name__ == "__main__":
    validate_file_pre_ingestion()
