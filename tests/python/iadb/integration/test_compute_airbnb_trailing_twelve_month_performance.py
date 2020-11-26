import pandas as pd
import pathlib
import pytest

from python.iadb import queries, seasonality, utils
from python.iadb.airbnb import (
    compute_airbnb_trailing_twelve_month_performance as airbnb_performance,
)
from python.iadb.airbnb.compute_airbnb_trailing_twelve_month_performance import CONFIGURATION_PATH

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent.parent / "resources" / "airbnb"


@pytest.fixture
def sample_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def prepared_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_results.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


def test_data_preparation_for_one_city(
    mocked_sonder_snowflake, seasonality_data, sample_airbnb_data, prepared_airbnb_data
):
    expected_df = prepared_airbnb_data
    city = "New Orleans"

    configurations = utils.load_configurations(CONFIGURATION_PATH)
    configurations["cities"] = [city]

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register(query=query, df=sample_airbnb_data)

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city, configurations=configurations, seasonality_indices=all_seasonality_indices
    )

    for property_id in sample_airbnb_data["property_id"].unique():
        prepped = prepared_df[prepared_df["property_id"] == property_id]
        expected = expected_df[expected_df["property_id"] == property_id]
        pd.testing.assert_frame_equal(
            prepped,
            expected,
        )

    pd.testing.assert_frame_equal(prepared_df, prepared_airbnb_data)
