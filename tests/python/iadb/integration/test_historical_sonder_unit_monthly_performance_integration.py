import boto3
import moto
import pandas as pd
import pytest
from click.testing import CliRunner

from python.iadb.historical_sonder_unit_monthly_performance import (
    S3Destination,
    get_all_seasonality_indices,
    get_sonder_historical_monthly_performance,
    main,
    prepare_data,
    push_to_s3,
)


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

    all_seasonality_indices = get_all_seasonality_indices(seasonality_data)
    all_units_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)
    prepared_units_df = prepare_data(all_units_df, all_seasonality_indices)
    assert isinstance(prepared_units_df, pd.DataFrame)

    pd.testing.assert_frame_equal(prepared_units_df, expected_prepared_data)


def test_push_to_s3(prepared_data, s3_connection):
    destination = S3Destination(bucket="test-bucket", key="path/to/datafile.csv")

    s3_connection.create_bucket(Bucket=destination.bucket)

    push_to_s3(prepared_data, destination=destination)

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
    mocker.patch(
        "python.iadb.historical_sonder_unit_monthly_performance.query_seasonality_indices",
        return_value=seasonality_data,
    )
    destination = S3Destination(bucket="test-bucket", key="path/to/datafile.csv")
    mocker.patch(
        "python.iadb.historical_sonder_unit_monthly_performance.get_destination",
        return_value=destination,
    )
    mocked_sonder_snowflake.register(df=sample_data)
    s3_connection.create_bucket(Bucket=destination.bucket)

    runner = CliRunner()
    result = runner.invoke(main, catch_exceptions=False)
    assert result.exit_code == 0

    retrieved = s3_connection.Object(destination.bucket, destination.key).get()
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)
