from python.bluesky.ingest_to_snowflake import ingest_to_snowflake
from python.bluesky.models.bluesky_report import Column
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
