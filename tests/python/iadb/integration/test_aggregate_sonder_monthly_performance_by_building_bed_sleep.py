import pandas as pd
from click.testing import CliRunner

from python.iadb import (
    aggregate_sonder_monthly_performance_by_building_bed_sleep as building_aggregation,
)
from python.iadb import utils


def put_dataframe_csv_to_s3(
    prepared_data: pd.DataFrame, s3_connection, location: utils.S3Location
) -> None:
    csv_string = prepared_data.to_csv(index=False)
    body = csv_string.encode("utf-8")
    s3_connection.put_object(Bucket=location.bucket, Key=location.key, Body=body)


def test_end_to_end(s3_connection, prepared_data, aggregated_building_data):
    # Put data to S3
    source = building_aggregation.get_source()
    put_dataframe_csv_to_s3(prepared_data, s3_connection, source)

    runner = CliRunner()
    result = runner.invoke(building_aggregation.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    destination = building_aggregation.get_destination()
    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["report_date"])

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, aggregated_building_data)


def test_end_to_end_succeeds_when_output_file_already_exists(s3_connection, prepared_data, aggregated_building_data):
    # Put data to S3
    source = building_aggregation.get_source()
    put_dataframe_csv_to_s3(prepared_data, s3_connection, source)

    destination = building_aggregation.get_destination()
    put_dataframe_csv_to_s3(aggregated_building_data, s3_connection, destination)

    runner = CliRunner()
    result = runner.invoke(building_aggregation.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["report_date"])

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, aggregated_building_data)


def test_end_to_end_without_writing_to_s3(
    prepared_data,
    s3_connection,
    mocker,
):
    # Put data to S3
    source = building_aggregation.get_source()
    put_dataframe_csv_to_s3(prepared_data, s3_connection, source)

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(building_aggregation.main, ["--no-s3"])
    assert result.exit_code == 0
    utils.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    prepared_data,
    sample_data,
    tmp_path,
    aggregated_building_data,
    s3_connection,
):
    # Put data to S3
    source = building_aggregation.get_source()
    put_dataframe_csv_to_s3(prepared_data, s3_connection, source)

    # Create temporary directory for output file
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "performance.csv"

    runner = CliRunner()
    result = runner.invoke(
        building_aggregation.main,
        ["--no-s3", "--save-filename", str(output_file_path)],
        catch_exceptions=False,
    )
    assert result.exit_code == 0
    assert output_file_path.is_file()
    written_df = pd.read_csv(output_file_path, parse_dates=["report_date"])
    pd.testing.assert_frame_equal(written_df, aggregated_building_data)


def test_end_to_end_read_and_save_local(
    prepared_data,
    sample_data,
    tmp_path,
    aggregated_building_data,
):
    # Create temporary directory for output files
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    input_file = input_dir / "unit-performance.csv"
    input_file.write_text(prepared_data.to_csv(index=False))

    # Create temporary directory for output files
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file = output_dir / "building-performance.csv"

    runner = CliRunner()
    result = runner.invoke(
        building_aggregation.main,
        [
            "--no-s3",
            "--save-filename",
            str(output_file),
            "--input-filename",
            str(input_file),
        ],
        catch_exceptions=False,
    )
    assert result.exit_code == 0
    assert output_file.is_file()
    written_df = pd.read_csv(output_file, parse_dates=["report_date"])
    pd.testing.assert_frame_equal(written_df, aggregated_building_data)


def test_end_to_end_reading_local_file_disables_upload_to_s3(
    prepared_data,
    sample_data,
    tmp_path,
    aggregated_building_data,
    mocker,
    caplog,
):
    # Create temporary directory for output files
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    input_file = input_dir / "unit-performance.csv"
    input_file.write_text(prepared_data.to_csv(index=False))

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(
        building_aggregation.main,
        [
            "--input-filename",
            str(input_file),
        ],
        catch_exceptions=False,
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
