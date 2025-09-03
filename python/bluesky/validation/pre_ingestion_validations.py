import csv
import io
from datetime import date
from dengbase.logger import logger
from pathlib import Path

from python.bluesky.errors import (
    CsvFormatError,
    EmptyFileError,
    HeaderMismatchError,
    InvalidFileExtensionError,
)
from python.bluesky.models.bluesky_report import BlueSkyReportConfig
from python.bluesky.utils.file_readers import (
    check_file_has_data,
    get_file_headers,
    get_supported_extensions,
    validate_file_extension,
)
from python.bluesky.utils.snowflake import get_sonder_snowflake


def _does_data_already_exist(report_date: date, report_config: BlueSkyReportConfig) -> bool:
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


def validate_file_extension_allowed(file_path: str) -> None:
    """Validate that file has an allowed extension. Raises InvalidFileExtensionError if not."""
    allowed_extensions = get_supported_extensions()

    if not validate_file_extension(file_path, allowed_extensions):
        file_extension = Path(file_path).suffix.lower()
        error_msg = (
            f"File extension '{file_extension}' is not allowed. "
            f"Allowed extensions: {allowed_extensions}"
        )
        logger.error(error_msg)
        raise InvalidFileExtensionError(error_msg)


def validate_file_not_empty(file_content: bytes, file_path: str) -> None:
    """Validate that file has data beyond headers. Raises EmptyFileError if empty."""
    file_extension = Path(file_path).suffix

    try:
        headers = get_file_headers(file_content, file_extension)

        if not headers:
            error_msg = f"File has no headers: {file_path}"
            logger.error(error_msg)
            raise EmptyFileError(error_msg)

        has_data = check_file_has_data(file_content, file_extension)

        if not has_data:
            error_msg = f"File has headers but no data rows: {file_path}"
            logger.error(error_msg)
            raise EmptyFileError(error_msg)

    except Exception as e:
        if isinstance(e, EmptyFileError):
            raise
        error_msg = f"Failed to validate file content: {str(e)}"
        logger.error(error_msg)
        raise EmptyFileError(error_msg)


def validate_column_headers_match(
    file_content: bytes, file_path: str, report_config: BlueSkyReportConfig
) -> None:
    file_extension = Path(file_path).suffix

    try:
        headers = get_file_headers(file_content, file_extension)
        expected_columns = set([column.name.upper() for column in report_config.columns])
        actual_columns = set([header.upper() for header in headers])

        missing_columns = expected_columns - actual_columns
        unexpected_columns = actual_columns - expected_columns

        if missing_columns or unexpected_columns:
            error_msg = (
                f"File headers do not match expected schema. "
                f"Missing columns: {sorted(missing_columns)}, "
                f"Unexpected columns: {sorted(unexpected_columns)}"
            )
            logger.error(error_msg)
            raise HeaderMismatchError(error_msg)

    except Exception as e:
        if isinstance(e, HeaderMismatchError):
            raise
        error_msg = f"Failed to validate column headers: {str(e)}"
        logger.error(error_msg)
        raise HeaderMismatchError(error_msg)


def check_data_overwrite_status(report_date: date, report_config: BlueSkyReportConfig) -> bool:
    """
    Check if data already exists for the given date and log appropriate message.
    Returns True if data exists (will be overwritten), False if new data.
    """
    data_exists = _does_data_already_exist(report_date, report_config)

    if data_exists:
        logger.warning(
            f"Data already exists for {report_date} in {report_config.target_table_fqn}. "
            f"This load will OVERWRITE existing data!"
        )
    else:
        logger.info(
            f"No existing data found for {report_date} in {report_config.target_table_fqn}. "
            f"This will be a new data load."
        )

    return data_exists


def validate_csv_format(file_content: bytes, file_path: str) -> None:
    file_extension = Path(file_path).suffix.lower().replace(".", "")
    delimiter_map = {"csv": ",", "txt": "|"}
    delimiter = delimiter_map[file_extension]

    try:
        text_content = file_content.decode("utf-8-sig")
        csv_file = io.StringIO(text_content)
        reader = csv.reader(csv_file, delimiter=delimiter)

        header_row = None
        expected_column_count = None
        malformed_rows = []  # type: ignore

        for row_number, row in enumerate(reader, 1):
            if not any(cell.strip() for cell in row if cell is not None):
                continue

            if header_row is None:
                header_row = row
                expected_column_count = len(row)
                continue

            current_column_count = len(row)
            if current_column_count != expected_column_count:
                malformed_rows.append(
                    {
                        "row_number": row_number,
                        "expected_columns": expected_column_count,
                        "actual_columns": current_column_count,
                    }
                )

        if malformed_rows:
            error_details = []
            for row_info in malformed_rows:
                error_details.append(
                    f"Row {row_info['row_number']}: expected {row_info['expected_columns']} "
                    f"columns but found {row_info['actual_columns']}"
                )

            error_msg = (
                f"CSV format validation failed for {file_path}. "
                f"Found {len(malformed_rows)} malformed rows:\n" + "\n".join(error_details)
            )
            logger.error(error_msg)
            raise CsvFormatError(error_msg)

    except UnicodeDecodeError as e:
        error_msg = f"Failed to decode file {file_path} as UTF-8: {str(e)}"
        logger.error(error_msg)
        raise CsvFormatError(error_msg)
    except Exception as e:
        if isinstance(e, CsvFormatError):
            raise
        error_msg = f"Failed to validate CSV format for {file_path}: {str(e)}"
        logger.error(error_msg)
        raise CsvFormatError(error_msg)
