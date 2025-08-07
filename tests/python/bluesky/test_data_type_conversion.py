import pandas as pd
import pytest

from python.bluesky.errors import IngestionException
from python.bluesky.ingest_to_snowflake import _apply_data_types, ingest_to_snowflake
from python.bluesky.models.bluesky_report import (
    BlueSkyReportConfig,
    Bucket,
    Column,
    Database,
    Destination,
    Source,
)
from tests.python.bluesky.conftest import SampleReportData, assert_table_size


def test_data_type_conversion_with_nulls_and_empty_strings(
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
            ["sample text1", "123.45", "45", "2024-01-15 12:00:00"],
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


def test_apply_data_types_success():
    """Test that _apply_data_types correctly converts data types and sets dataframe dtypes"""
    # Create test data
    df = pd.DataFrame(
        {
            "TEXT_FIELD": ["sample text", "another text", ""],
            "NUMERIC_FIELD": ["123", "456.78", "789"],
            "FLOAT_FIELD": ["45.67", "12.34", "0.01"],
            "DATE_FIELD": ["2024-01-15", "2024-02-20", "2024-03-10"],
        }
    )

    # Create report config with column definitions
    columns = [
        Column(name="text_field", type="varchar", description="VARCHAR test field"),
        Column(name="numeric_field", type="number", description="NUMBER test field"),
        Column(name="float_field", type="float", description="FLOAT test field"),
        Column(name="date_field", type="date", description="DATE test field"),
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
            database=Database(development="test_db", staging="test_db", production="test_db"),
            database_schema="TEST_SCHEMA",
            table="TEST_TABLE",
        ),
        columns=columns,
    )

    # Apply data types
    result_df = _apply_data_types(df, report_config)

    # Assert on dataframe dtypes
    assert result_df["TEXT_FIELD"].dtype == "string"
    # pd.to_numeric can return either int64 or float64
    assert result_df["NUMERIC_FIELD"].dtype in ["int64", "float64"]
    assert result_df["FLOAT_FIELD"].dtype == "float64"
    assert result_df["DATE_FIELD"].dtype == "datetime64[ns]"

    # Verify data was converted correctly
    assert result_df["TEXT_FIELD"].iloc[0] == "sample text"
    assert result_df["NUMERIC_FIELD"].iloc[0] == 123
    assert result_df["FLOAT_FIELD"].iloc[0] == 45.67
    assert pd.to_datetime("2024-01-15") == result_df["DATE_FIELD"].iloc[0]


@pytest.fixture
def invalid_data_test_cases():
    """Fixture providing test cases for invalid data type conversion"""
    return [
        {
            "column_name": "numeric_field",
            "column_type": "number",
            "invalid_value": "not_a_number",
            "expected_error": "Data type conversion failed for column 'NUMERIC_FIELD'",
        },
        {
            "column_name": "float_field",
            "column_type": "float",
            "invalid_value": "not_a_float",
            "expected_error": "Data type conversion failed for column 'FLOAT_FIELD'",
        },
        {
            "column_name": "date_field",
            "column_type": "date",
            "invalid_value": "not_a_date",
            "expected_error": "Data type conversion failed for column 'DATE_FIELD'",
        },
    ]


def test_apply_data_types_invalid_data(invalid_data_test_cases):
    """Test that _apply_data_types fails appropriately with invalid data for different types"""

    for test_case in invalid_data_test_cases:
        # Create test data with only one problematic column
        df = pd.DataFrame(
            {
                "TEXT_FIELD": ["valid text"],
                test_case["column_name"].upper(): [test_case["invalid_value"]],
            }
        )

        # Create column definition for the problematic column only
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
                database=Database(development="test_db", staging="test_db", production="test_db"),
                database_schema="TEST_SCHEMA",
                table="TEST_TABLE",
            ),
            columns=columns,
        )

        with pytest.raises(IngestionException, match=test_case["expected_error"]):
            _apply_data_types(df, report_config)
