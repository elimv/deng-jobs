import pandas as pd
import pytest
from click.testing import CliRunner

from python.iadb import augment_sonder_building_bed_sleep_data as augment_buildings
from python.iadb import queries, utils


@pytest.fixture(autouse=True)
def set_current_utc_time(mocker, createdon_datetime):
    mocker.patch.object(
        augment_buildings, "get_current_utc_datetime", return_value=createdon_datetime
    )


@pytest.fixture
def mocked_database(
    mocked_sonder_snowflake,
    walkscore_data,
    trulia_neighborhood_data,
    sonder_airbnb_review_data,
    sonder_building_feature_data,
):
    # Register queries
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("sonder walkscores"), dataframe=walkscore_data
    )
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("sonder trulia neighborhood"), dataframe=trulia_neighborhood_data
    )
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("sonder airbnb reviews aggregated by building-bed-sleep"),
        dataframe=sonder_airbnb_review_data,
    )
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("sonder building features"), dataframe=sonder_building_feature_data
    )


def test_end_to_end(
    mocked_database,
    s3_connection,
    test_bucket_name,
    aggregated_building_data,
    building_data_augmented_with_features,
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/sonder_forecasting/"
            "sonder-building-bed-sleep-aggregation.csv"
        ),
    )

    runner = CliRunner()
    result = runner.invoke(augment_buildings.main)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/sonder_forecasting/"
        "sonder-building-bed-sleep-aggregation-with-additional-features.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "first_unit_live_date",
            "latest_unit_live_date",
            "first_unit_approx_dead_date",
            "latest_unit_approx_dead_date",
            "report_date",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, building_data_augmented_with_features)


def test_end_to_end_succeeds_when_output_file_already_exists(
    mocked_database,
    s3_connection,
    test_bucket_name,
    aggregated_building_data,
    building_data_augmented_with_features,
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/sonder_forecasting/"
            "sonder-building-bed-sleep-aggregation.csv"
        ),
    )

    destination = augment_buildings.get_destination()
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=destination.bucket,
        key=destination.key,
    )

    runner = CliRunner()
    result = runner.invoke(augment_buildings.main)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=(
            "investment_analyst_database/sonder_forecasting/"
            "sonder-building-bed-sleep-aggregation-with-additional-features.csv"
        ),
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "first_unit_live_date",
            "latest_unit_live_date",
            "first_unit_approx_dead_date",
            "latest_unit_approx_dead_date",
            "report_date",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, building_data_augmented_with_features)


def test_end_to_end_without_writing_to_s3(
    mocked_database, s3_connection, mocker, aggregated_building_data, test_bucket_name
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/sonder_forecasting/"
            "sonder-building-bed-sleep-aggregation.csv"
        ),
    )

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(augment_buildings.main, ["--no-s3"])
    assert result.exit_code == 0
    utils.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    mocked_database,
    tmp_path,
    aggregated_building_data,
    s3_connection,
    building_data_augmented_with_features,
    test_bucket_name,
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/sonder_forecasting/"
            "sonder-building-bed-sleep-aggregation.csv"
        ),
    )

    # Create temporary directory for output file
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "augmented.csv"

    runner = CliRunner()
    result = runner.invoke(
        augment_buildings.main,
        ["--no-s3", "--save-filename", str(output_file_path)],
    )
    assert result.exit_code == 0
    assert output_file_path.is_file()
    written_df = pd.read_csv(
        output_file_path,
        parse_dates=[
            "first_unit_live_date",
            "latest_unit_live_date",
            "first_unit_approx_dead_date",
            "latest_unit_approx_dead_date",
            "report_date",
            "createdon",
        ],
    )
    pd.testing.assert_frame_equal(written_df, building_data_augmented_with_features)


def test_end_to_end_read_and_save_local(
    mocked_database,
    tmp_path,
    aggregated_building_data,
    building_data_augmented_with_features,
):
    # Create temporary directory for output files
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    input_file = input_dir / "building-performance.csv"
    input_file.write_text(aggregated_building_data.to_csv(index=False))

    # Create temporary directory for output files
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file = output_dir / "augmented.csv"

    runner = CliRunner()
    result = runner.invoke(
        augment_buildings.main,
        [
            "--no-s3",
            "--save-filename",
            str(output_file),
            "--input-filename",
            str(input_file),
        ],
    )
    assert result.exit_code == 0
    assert output_file.is_file()
    written_df = pd.read_csv(
        output_file,
        parse_dates=[
            "first_unit_live_date",
            "latest_unit_live_date",
            "first_unit_approx_dead_date",
            "latest_unit_approx_dead_date",
            "report_date",
            "createdon",
        ],
    )
    pd.testing.assert_frame_equal(written_df, building_data_augmented_with_features)


def test_end_to_end_reading_local_file_disables_upload_to_s3(
    mocked_database,
    tmp_path,
    aggregated_building_data,
    building_data_augmented_with_features,
    mocker,
    caplog,
):
    # Create temporary directory for output files
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    input_file = input_dir / "building-performance.csv"
    input_file.write_text(aggregated_building_data.to_csv(index=False))

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(
        augment_buildings.main,
        [
            "--input-filename",
            str(input_file),
        ],
    )
    assert result.exit_code == 0
    utils.push_to_s3.assert_not_called()

    # Ensure warning was logged
    expected_message = "Skipping writing results to S3!"
    matches = [
        rec
        for rec in caplog.records
        if (rec.levelname == "WARNING") and (rec.message == expected_message)
    ]
    assert len(matches) == 1
