from pathlib import Path

import pandas as pd
import pytest

from python.iadb.historical_sonder_unit_monthly_performance import (
    create_dataframe,
    prepare_data,
)

RESOURCES_DIR = Path(__file__).parent / "resources"


@pytest.fixture
def sample_data():
    df = pd.read_csv(
        RESOURCES_DIR / "historical_sonder_unit_monthly_performance_input_data.csv",
        parse_dates=["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"],
    )
    query_results = df.to_dict(orient="records")
    return create_dataframe(query_results)


@pytest.fixture
def prepared_data():
    df = pd.read_csv(
        RESOURCES_DIR / "historical_sonder_unit_monthly_performance_results.csv",
        parse_dates=["month_date"],
    )
    return df


@pytest.fixture
def seasonality_data():
    df = pd.read_csv(RESOURCES_DIR / "seasonality_test_data.csv")
    return df.to_dict(orient="records")


@pytest.fixture
def mock_query_seasonality_indices(mocker, seasonality_data):
    mocker.patch(
        "python.iadb.historical_sonder_unit_monthly_performance.query_seasonality_indices",
        return_value=seasonality_data,
    )


@pytest.mark.usefixtures("mock_query_seasonality_indices")
def test_data_preparation(sample_data, prepared_data):
    prepared_units_df = prepare_data(sample_data)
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
    pd.testing.assert_frame_equal(columns_of_interest, prepared_data)
