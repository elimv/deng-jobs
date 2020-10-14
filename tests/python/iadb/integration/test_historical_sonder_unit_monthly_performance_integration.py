import pandas as pd
import pytest

from python.iadb.historical_sonder_unit_monthly_performance import prepare_data


@pytest.fixture
def mock_query_seasonality_indices(mocker, seasonality_data):
    mocker.patch(
        "python.iadb.historical_sonder_unit_monthly_performance.query_seasonality_indices",
        return_value=seasonality_data,
    )


@pytest.mark.usefixtures("mock_query_seasonality_indices")
def test_data_preparation(sample_data, prepared_data):
    expected_prepared_data = prepared_data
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
    pd.testing.assert_frame_equal(columns_of_interest, expected_prepared_data)
