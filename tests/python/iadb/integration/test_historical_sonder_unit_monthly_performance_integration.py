import re

import boto3
import moto
import pandas as pd
import pytest
from click.testing import CliRunner

from python.iadb import historical_sonder_unit_monthly_performance as unit_performance


@pytest.fixture
def s3_connection(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    with moto.mock_s3():
        conn = boto3.resource("s3", region_name="us-east-1")
        yield conn


def test_data_preparation(
    mocked_sonder_snowflake, seasonality_data, sample_data, prepared_data
):
    expected_prepared_data = prepared_data
    mocked_sonder_snowflake.register(df=sample_data)

    all_seasonality_indices = unit_performance.get_all_seasonality_indices(
        seasonality_data
    )
    all_units_df = unit_performance.get_sonder_historical_monthly_performance(
        mocked_sonder_snowflake
    )
    prepared_units_df = unit_performance.prepare_data(
        all_units_df, all_seasonality_indices
    )

    assert isinstance(prepared_units_df, pd.DataFrame)

    pd.testing.assert_frame_equal(prepared_units_df, expected_prepared_data)


def test_unit_is_skipped_if_no_seasonality_indices_are_available(
    mocked_sonder_snowflake,
    seasonality_data,
    data_with_some_bad_city,
    prepared_data,
    caplog,
):
    expected_prepared_data = prepared_data
    mocked_sonder_snowflake.register(df=data_with_some_bad_city)

    all_seasonality_indices = unit_performance.get_all_seasonality_indices(
        seasonality_data
    )
    all_units_df = unit_performance.get_sonder_historical_monthly_performance(
        mocked_sonder_snowflake
    )
    prepared_units_df = unit_performance.prepare_data(
        all_units_df, all_seasonality_indices
    )

    message_pattern = re.compile("^Skipping unit .* No seasonality indices")
    matches = [
        rec
        for rec in caplog.records
        if (rec.levelname == "WARNING") and (message_pattern.match(rec.message))
    ]
    assert len(matches) == 1
    pd.testing.assert_frame_equal(prepared_units_df, expected_prepared_data)


def test_push_to_s3(prepared_data, s3_connection):
    destination = unit_performance.S3Destination(
        bucket="test-bucket", key="path/to/datafile.csv"
    )

    s3_connection.create_bucket(Bucket=destination.bucket)

    unit_performance.push_to_s3(prepared_data, destination=destination)

    retrieved = s3_connection.Object(destination.bucket, destination.key).get()
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)


def test_end_to_end(
    s3_connection,
    prepared_data,
    sample_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
):
    mocker.patch.object(
        unit_performance,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    destination = unit_performance.S3Destination(
        bucket="test-bucket", key="path/to/datafile.csv"
    )
    mocker.patch.object(
        unit_performance,
        "get_destination",
        return_value=destination,
    )
    mocked_sonder_snowflake.register(df=sample_data)
    s3_connection.create_bucket(Bucket=destination.bucket)

    runner = CliRunner()
    result = runner.invoke(unit_performance.main, catch_exceptions=False)
    assert result.exit_code == 0

    retrieved = s3_connection.Object(destination.bucket, destination.key).get()
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)


def test_end_to_end_without_writing_to_s3(
    sample_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
):
    mocker.patch.object(
        unit_performance,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    mocker.patch.object(
        unit_performance,
        "push_to_s3",
    )

    mocked_sonder_snowflake.register(df=sample_data)

    runner = CliRunner()
    result = runner.invoke(unit_performance.main, ["--no-s3"], catch_exceptions=False)
    assert result.exit_code == 0
    unit_performance.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    prepared_data,
    sample_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    tmp_path,
):
    mocker.patch.object(
        unit_performance,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "performance.csv"

    mocked_sonder_snowflake.register(df=sample_data)

    runner = CliRunner()
    result = runner.invoke(
        unit_performance.main,
        ["--no-s3", "--save-filename", str(output_file_path)],
        catch_exceptions=False,
    )
    assert result.exit_code == 0
    assert output_file_path.is_file()
    written_df = pd.read_csv(output_file_path, parse_dates=["month_date"])
    pd.testing.assert_frame_equal(written_df, prepared_data)
