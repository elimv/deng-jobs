import io
import os
import pandas as pd
import pytest
import tempfile
from botocore.response import StreamingBody

from python.bluesky.ingest_to_snowflake import _generate_dataframe, ingest_to_snowflake
from python.bluesky.models.bluesky_report import (
    BlueSkyReportConfig,
    Bucket,
    Column,
    Database,
    Destination,
    Source,
)
from tests.python.bluesky.conftest import SampleReportData, assert_table_size


def test_data_type_conversion_end_to_end(
    mock_s3,
    set_up_testing_database,
    sonder_runner_snowflake,
    cli_runner,
    clear_loggers,
    report_config_factory,
    tmp_path,
    monkeypatch,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    test_data = SampleReportData(
        columns=[
            Column(name="text_field", type="varchar", description="VARCHAR test field"),
            Column(name="numeric_field", type="number", description="NUMBER test field"),
            Column(name="float_field", type="float", description="FLOAT test field"),
            Column(name="date_field", type="date", description="DATE test field"),
        ],
        values=[
            ["sample text", "123", "45.67", "2024-01-15"],
            ["sample text1", "1234", "45", "2024-01-15 12:00:00"],
            ["", "", "", ""],
            [None, None, None, None],
        ],
    )

    report_config = report_config_factory(
        name="data_type_test",
        type="oracle_rna",
        source_bucket="test-bucket",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table="DATA_TYPE_TEST_TABLE",
        columns=test_data.columns,
    )
    report_config.write_yaml_to_report_file_path()

    # Set up S3 with test data
    mock_s3.create_bucket(Bucket="test-bucket")
    mock_s3.put_object(
        Bucket="test-bucket",
        Key="oracle_rna/data_type_test_2024-01-15.csv",
        Body=test_data.to_csv(),
    )

    def mock_get_s3_key(*args, **kwargs):
        return "oracle_rna/data_type_test_2024-01-15.csv"

    monkeypatch.setattr("python.bluesky.ingest_to_snowflake._get_s3_key", mock_get_s3_key)

    # Run ingestion
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            "data_type_test",
            "--report-type",
            "oracle_rna",
            "--report-date",
            "2024-01-15",
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, f"Ingestion failed: {ingest_result.output}"

    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 4)


def test_generate_dataframe_success():
    """Test that _generate_dataframe correctly converts data types and sets dataframe dtypes"""
    test_data = SampleReportData(
        columns=[
            Column(name="text_field", type="varchar", description="VARCHAR test field"),
            Column(name="numeric_field", type="number", description="NUMBER test field"),
            Column(name="float_field", type="float", description="FLOAT test field"),
            Column(name="date_field", type="date", description="DATE test field"),
        ],
        values=[
            ["sample text", "123", "45.67", "2024-01-15"],
            ["another text", "456", "12.34", "2024-02-20"],
            ["", None, None, "2024-03-10"],
        ],
    )

    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as temp_file:
        temp_file.write(test_data.to_csv().decode("utf-8"))
        temp_file_path = temp_file.name

    try:
        with open(temp_file_path, "rb") as f:
            file_content = f.read()

        file_obj = StreamingBody(io.BytesIO(file_content), len(file_content))

        report_config = BlueSkyReportConfig(
            name="test_report",
            type="oracle_rna",
            description="Test report for data type conversion",
            environment="development",
            source=Source(
                bucket=Bucket(
                    development="test-bucket", staging="test-bucket", production="test-bucket"
                )
            ),
            destination=Destination(
                database=Database(development="test_db", staging="test_db", production="test_db"),
                database_schema="TEST_SCHEMA",
                table="TEST_TABLE",
            ),
            columns=test_data.columns,
        )

        result_df = _generate_dataframe("csv", file_obj, report_config)

        assert result_df["TEXT_FIELD"].dtype == "string"
        assert result_df["NUMERIC_FIELD"].dtype == "Int64"
        assert result_df["FLOAT_FIELD"].dtype == "float64"
        assert result_df["DATE_FIELD"].dtype == "datetime64[ns]"

        assert result_df["TEXT_FIELD"].iloc[0] == "sample text"
        assert result_df["NUMERIC_FIELD"].iloc[0] == 123
        assert result_df["FLOAT_FIELD"].iloc[0] == 45.67
        assert pd.to_datetime("2024-01-15") == result_df["DATE_FIELD"].iloc[0]

    finally:
        os.unlink(temp_file_path)


@pytest.fixture
def invalid_data_test_cases():
    """Fixture providing test cases for invalid data type conversion"""
    return [
        {
            "column_name": "numeric_field",
            "column_type": "number",
            "invalid_value": "not_a_number",
            "expected_error": "Data type conversion failed",
        },
        {
            "column_name": "float_field",
            "column_type": "float",
            "invalid_value": "not_a_float",
            "expected_error": "Data type conversion failed",
        },
        {
            "column_name": "date_field",
            "column_type": "date",
            "invalid_value": "not_a_date",
            "expected_error": "Date conversion failed for column",
        },
    ]


def test_generate_dataframe_invalid_data(invalid_data_test_cases):
    """Test that _generate_dataframe fails appropriately with invalid data for different types"""

    for test_case in invalid_data_test_cases:
        test_data = SampleReportData(
            columns=[
                Column(name="text_field", type="varchar", description="VARCHAR test field"),
                Column(
                    name=test_case["column_name"],
                    type=test_case["column_type"],
                    description=f"{test_case['column_type'].upper()} test field",
                ),
            ],
            values=[
                ["valid text", test_case["invalid_value"]],
            ],
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as temp_file:
            temp_file.write(test_data.to_csv().decode("utf-8"))
            temp_file_path = temp_file.name

        try:
            with open(temp_file_path, "rb") as f:
                file_content = f.read()

            file_obj = StreamingBody(io.BytesIO(file_content), len(file_content))

            columns = [
                Column(name="text_field", type="varchar", description="VARCHAR test field"),
                Column(
                    name=test_case["column_name"],
                    type=test_case["column_type"],
                    description=f"{test_case['column_type'].upper()} test field",
                ),
            ]

            report_config = BlueSkyReportConfig(
                name="test_report",
                type="oracle_rna",
                description="Test report for data type conversion",
                environment="development",
                source=Source(
                    bucket=Bucket(
                        development="test-bucket", staging="test-bucket", production="test-bucket"
                    )
                ),
                destination=Destination(
                    database=Database(
                        development="test_db", staging="test_db", production="test_db"
                    ),
                    database_schema="TEST_SCHEMA",
                    table="TEST_TABLE",
                ),
                columns=columns,
            )

            with pytest.raises(ValueError, match=test_case["expected_error"]):
                _generate_dataframe("csv", file_obj, report_config)

        finally:
            os.unlink(temp_file_path)
