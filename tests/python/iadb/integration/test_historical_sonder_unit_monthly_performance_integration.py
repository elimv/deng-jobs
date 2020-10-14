import pandas as pd

from python.iadb.historical_sonder_unit_monthly_performance import (
    prepare_data,
    get_all_seasonality_indices, get_sonder_historical_monthly_performance,
)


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
