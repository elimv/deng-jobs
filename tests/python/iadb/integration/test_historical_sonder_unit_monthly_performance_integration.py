import boto3
import moto
import pandas as pd
import pytest

from python.iadb.historical_sonder_unit_monthly_performance import (
    prepare_data,
    get_all_seasonality_indices, get_sonder_historical_monthly_performance, push_to_s3,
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

    expected_columns = [
        "unit_id",
        "month_date",
        "building_bed_sleep_id",
        "city",
        "bedroom_count",
        "booked_days_ttm",
        "bookable_days_ttm",
        "unadjusted_str_ttm",
        "fully_adjusted_str_ttm",
        "official_str_ttm",
        "official_bookable_days_ttm",
    ]

    columns_of_interest = prepared_units_df[expected_columns]
    pd.testing.assert_frame_equal(columns_of_interest, expected_prepared_data)


def test_push_to_s3(prepared_data, s3_connection):
    test_bucket_name = "test-bucket"
    key = "path/to/datafile.csv"

    s3_connection.create_bucket(Bucket=test_bucket_name)

    destination_path = f"s3://{test_bucket_name}/{key}"
    push_to_s3(prepared_data, destination=destination_path)

    retrieved = s3_connection.Object(test_bucket_name, key).get()
    contents = retrieved["Body"].read().decode("utf-8")

    expected_csv_string = prepared_data.to_csv()
    assert contents == expected_csv_string
