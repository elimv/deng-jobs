import io
import openpyxl
import pytest
from click.testing import CliRunner
from unittest.mock import Mock, patch

from python.bluesky.errors import CompositeValidationError
from python.bluesky.validate_file_pre_ingestion import (
    _run_comprehensive_validation,
    validate_file_pre_ingestion,
)


@pytest.fixture
def mock_report_config():
    config = Mock()
    config.target_table_fqn = "DB.SCHEMA.TABLE"
    config.source_bucket = "test-bucket"
    config.type = "oracle_rna"

    mock_column1 = Mock()
    mock_column1.name = "PRIMARY_KEY_ID"
    mock_column2 = Mock()
    mock_column2.name = "NAME"
    config.columns = [mock_column1, mock_column2]

    return config


@pytest.fixture
def cli_runner():
    return CliRunner()


@pytest.fixture
def sample_xlsx_content():
    """Create a real xlsx file as bytes for testing"""
    workbook = openpyxl.Workbook()
    worksheet = workbook.active

    worksheet["A1"] = "PRIMARY_KEY_ID"
    worksheet["B1"] = "NAME"

    worksheet["A2"] = 1
    worksheet["B2"] = "Test Sample 1"
    worksheet["A3"] = 2
    worksheet["B3"] = "Test Sample 2"

    xlsx_buffer = io.BytesIO()
    workbook.save(xlsx_buffer)
    xlsx_buffer.seek(0)

    return xlsx_buffer.getvalue()


@pytest.fixture
def sample_csv_content():
    """Create a real CSV file as bytes for testing"""
    csv_data = "PRIMARY_KEY_ID,NAME\n1,Test Sample 1"
    return csv_data.encode("utf-8")


@patch("python.bluesky.validate_file_pre_ingestion.get_s3_client")
@patch("python.bluesky.validate_file_pre_ingestion.BlueSkyReportConfig.from_yaml")
@patch("python.bluesky.validate_file_pre_ingestion._get_report_s3_key")
@patch("python.bluesky.validation.pre_ingestion_validations.get_sonder_snowflake")
def test_xlsx_file_end_to_end_validation(
    mock_snowflake,
    mock_get_key,
    mock_from_yaml,
    mock_get_s3_client,
    mock_s3,
    mock_report_config,
    sample_xlsx_content,
    cli_runner,
):
    """Test end-to-end validation with a real xlsx file uploaded to mocked S3"""
    bucket_name = "test-bucket"
    s3_key = "reports/sample_report/2024-01-15/sample_report.xlsx"

    mock_get_s3_client.return_value = mock_s3
    mock_s3.create_bucket(Bucket=bucket_name)
    mock_s3.put_object(Bucket=bucket_name, Key=s3_key, Body=sample_xlsx_content)

    mock_report_config.source_bucket = bucket_name
    mock_report_config.type = "marriott_fdf"
    mock_from_yaml.return_value = mock_report_config
    mock_get_key.return_value = s3_key

    mock_snowflake_conn = Mock()
    mock_snowflake_conn.ret_query.return_value = []
    mock_snowflake.return_value = mock_snowflake_conn

    result = cli_runner.invoke(
        validate_file_pre_ingestion,
        [
            "--report-name",
            "sample_report",
            "--report-type",
            "marriott_fdf",
            "--report-date",
            "2024-01-15",
            "--environment",
            "development",
        ],
    )

    assert result.exit_code == 0


@patch("python.bluesky.validate_file_pre_ingestion.get_s3_client")
@patch("python.bluesky.validate_file_pre_ingestion.BlueSkyReportConfig.from_yaml")
@patch("python.bluesky.validate_file_pre_ingestion._get_report_s3_key")
@patch("python.bluesky.validation.pre_ingestion_validations.get_sonder_snowflake")
def test_csv_file_end_to_end_validation(
    mock_snowflake,
    mock_get_key,
    mock_from_yaml,
    mock_get_s3_client,
    mock_s3,
    mock_report_config,
    sample_csv_content,
    cli_runner,
):
    """Test end-to-end validation with a real CSV file uploaded to mocked S3"""
    bucket_name = "test-bucket"
    s3_key = "reports/sample_report/2024-01-15/sample_report.csv"

    mock_get_s3_client.return_value = mock_s3
    mock_s3.create_bucket(Bucket=bucket_name)
    mock_s3.put_object(Bucket=bucket_name, Key=s3_key, Body=sample_csv_content)

    mock_report_config.source_bucket = bucket_name
    mock_report_config.type = "oracle_rna"
    mock_from_yaml.return_value = mock_report_config
    mock_get_key.return_value = s3_key

    mock_snowflake_conn = Mock()
    mock_snowflake_conn.ret_query.return_value = []
    mock_snowflake.return_value = mock_snowflake_conn

    result = cli_runner.invoke(
        validate_file_pre_ingestion,
        [
            "--report-name",
            "sample_report",
            "--report-type",
            "oracle_rna",
            "--report-date",
            "2024-01-15",
            "--environment",
            "development",
        ],
    )

    assert result.exit_code == 0


@patch("python.bluesky.validate_file_pre_ingestion.check_data_overwrite_status")
@patch("python.bluesky.validate_file_pre_ingestion._download_from_s3")
def test_comprehensive_validation_all_three_failures(
    mock_download, mock_overwrite_check, mock_report_config
):
    """Test that _run_comprehensive_validation collects all three validation errors"""
    # Create empty file content with invalid extension - triggers all 3 validation failures
    invalid_content = b""
    mock_file_obj = Mock()
    mock_file_obj.read.return_value = invalid_content
    mock_download.return_value = mock_file_obj
    mock_overwrite_check.return_value = False

    # Test with unsupported extension (.doc) and empty file
    with pytest.raises(CompositeValidationError) as exc_info:
        _run_comprehensive_validation("test.doc", mock_report_config, Mock())

    composite_error = exc_info.value
    assert len(composite_error.errors) == 3  # Extension, empty file, header mismatch

    error_message = str(composite_error)
    assert "Multiple validation errors occurred:" in error_message
    assert "File extension '.doc' is not allowed" in error_message
    assert "Failed to validate file content" in error_message
    assert "Failed to validate column headers" in error_message
