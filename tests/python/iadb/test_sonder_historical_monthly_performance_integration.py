from pathlib import Path

import pandas as pd
import pytest

from python.iadb.sonder_historical_monthly_performance import (
    create_dataframe,
    prepare_data,
)

RESOURCES_DIR = Path(__file__).parent / "resources"


@pytest.fixture
def sample_data():
    df = pd.read_csv(
        RESOURCES_DIR / "sonder_historical_monthly_performance_test_data.csv",
        parse_dates=["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"],
    )
    query_results = df.to_dict(orient="records")
    return create_dataframe(query_results)


@pytest.fixture
def seasonality_data():
    df = pd.read_csv(RESOURCES_DIR / "seasonality_test_data.csv")
    return df.to_dict(orient="records")


@pytest.fixture
def mock_query_seasonality_indices(mocker, seasonality_data):
    mocker.patch(
        "python.iadb.sonder_historical_monthly_performance.query_seasonality_indices",
        return_value=seasonality_data,
    )


@pytest.mark.usefixtures("mock_query_seasonality_indices")
def test_end_to_end_data_preparation(sample_data):
    prepared_units_df = prepare_data(sample_data)
    assert isinstance(prepared_units_df, pd.DataFrame)

    expected_columns = {
        "building_bed_sleep_id",
        "report_date",
        "ttm_bookable_days",
        "ttm_booked_days",
        "ttm_occupancy",
        "ttm_revenue",
        "ttm_revpar",
        "ttm_adjusted_revpar",
        "createdon",
    }

    assert expected_columns == set(prepared_units_df.columns)
