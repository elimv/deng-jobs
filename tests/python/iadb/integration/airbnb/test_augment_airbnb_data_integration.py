import json
import pandas as pd
import pytest
from click.testing import CliRunner

from python.iadb import queries
from python.iadb.airbnb import augment_airbnb_data as augment_airbnb


@pytest.fixture(autouse=True)
def set_current_utc_time(mocker, createdon_datetime):
    mocker.patch.object(augment_airbnb, "get_current_utc_datetime", return_value=createdon_datetime)


@pytest.fixture
def mocked_database(
    mocked_sonder_snowflake,
    airbnb_walkscore_data,
    airbnb_trulia_neighborhood_data,
    airbnb_property_details,
):
    # Register queries
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb walkscores"), df=airbnb_walkscore_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city trulia neighborhood", city="New Orleans"),
        df=airbnb_trulia_neighborhood_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city property details", city="New Orleans"),
        df=airbnb_property_details,
    )
    return mocked_sonder_snowflake


@pytest.fixture
def mocked_database_multiple_cities(
    mocked_sonder_snowflake,
    airbnb_walkscore_data,
    airbnb_trulia_neighborhood_data,
    airbnb_property_details,
    airbnb_montreal_trulia_neighborhood_data,
    airbnb_montreal_property_details,
):
    # Register queries
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb walkscores"), df=airbnb_walkscore_data
    )
    mocked_sonder_snowflake.register(  # This query will be called twice
        query=queries.get_query("airbnb walkscores"), df=airbnb_walkscore_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city trulia neighborhood", city="New Orleans"),
        df=airbnb_trulia_neighborhood_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city property details", city="New Orleans"),
        df=airbnb_property_details,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city trulia neighborhood", city="Montreal"),
        df=airbnb_montreal_trulia_neighborhood_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb city property details", city="Montreal"),
        df=airbnb_montreal_property_details,
    )
    return mocked_sonder_snowflake


def test_end_to_end_with_one_city(
    mocked_database,
    s3_connection,
    test_bucket_name,
    prepared_neworleans_airbnb_data,
    augmented_neworleans_airbnb_data,
    configurations_customizer,
    temporary_current_working_directory,
):
    city = "New Orleans"
    configurations_customizer.load(augment_airbnb.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(augment_airbnb)

    manifest = {
        "job_run": "job-run_2021-01-07T03:34:42",
        "city_results": [
            {
                "city": "New Orleans",
                "file_name": "new_orleans-airbnb-performance.csv",
                "job_run": "job-run_2021-01-07T03:34:42",
            }
        ],
    }

    # Put manifest to S3
    s3_connection.put_string_to_s3(
        json.dumps(manifest, indent=2),
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "airbnb-performance-results-manifest.json"
        ),
    )

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_neworleans_airbnb_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "job-run_2021-01-07T03:34:42/new_orleans-airbnb-performance.csv"
        ),
    )

    runner = CliRunner()
    result = runner.invoke(augment_airbnb.main)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=(
            "investment_analyst_database/airbnb_forecasting/"
            "job-run_2021-01-07T03:34:42/new_orleans-augmented-airbnb-data.csv"
        ),
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "reporting_month",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, augmented_neworleans_airbnb_data)


def test_end_to_end_with_multiple_cities(
    mocked_database_multiple_cities,
    s3_connection,
    test_bucket_name,
    prepared_neworleans_airbnb_data,
    augmented_neworleans_airbnb_data,
    prepared_montreal_airbnb_data,
    augmented_montreal_airbnb_data,
    configurations_customizer,
    temporary_current_working_directory,
):
    cities = ["Montreal", "New Orleans"]
    configurations_customizer.load(augment_airbnb.CONFIGURATION_PATH)
    configurations_customizer.cities = cities
    configurations_customizer.patch(augment_airbnb)

    manifest = {
        "job_run": "job-run_2021-01-07T03:34:42",
        "city_results": [
            {
                "city": "New Orleans",
                "file_name": "new_orleans-airbnb-performance.csv",
                "job_run": "job-run_2021-01-07T03:34:42",
            },
            {
                "city": "Montreal",
                "file_name": "montreal-airbnb-performance.csv",
                "job_run": "job-run_2021-01-07T03:34:42",
            },
        ],
    }

    # Put manifest to S3
    s3_connection.put_string_to_s3(
        json.dumps(manifest, indent=2),
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "airbnb-performance-results-manifest.json"
        ),
    )

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_neworleans_airbnb_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "job-run_2021-01-07T03:34:42/new_orleans-airbnb-performance.csv"
        ),
    )
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_montreal_airbnb_data,
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "job-run_2021-01-07T03:34:42/montreal-airbnb-performance.csv"
        ),
    )

    runner = CliRunner()
    result = runner.invoke(augment_airbnb.main)
    assert result.exit_code == 0

    for city, expected_data in [
        ("montreal", augmented_montreal_airbnb_data),
        ("new_orleans", augmented_neworleans_airbnb_data),
    ]:
        # Get data from S3
        retrieved = s3_connection.get_object(
            Bucket=test_bucket_name,
            Key=(
                "investment_analyst_database/airbnb_forecasting/"
                f"job-run_2021-01-07T03:34:42/{city}-augmented-airbnb-data.csv"
            ),
        )
        retrieved_df = pd.read_csv(
            retrieved["Body"],
            parse_dates=[
                "reporting_month",
                "createdon",
            ],
        )

        # Verify data is as expected
        pd.testing.assert_frame_equal(retrieved_df, expected_data)
