import pandas as pd
import pathlib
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


def test_end_to_end(
    mocked_database,
    s3_connection,
    test_bucket_name,
    prepared_neworleans_airbnb_data,
    augmented_neworleans_airbnb_data,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.load(augment_airbnb.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(augment_airbnb)

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_neworleans_airbnb_data,
        bucket=test_bucket_name,
        key="investment_analyst_database/airbnb_forecasting/airbnb-performance.csv",
    )

    runner = CliRunner()
    result = runner.invoke(augment_airbnb.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/airbnb_forecasting/"
        "airbnb-performance-with-additional-features.csv",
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
