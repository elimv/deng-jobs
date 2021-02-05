import pandas as pd
import pathlib
import pytest

import python.iadb.hotel.compute_str_hotel_trailing_twelve_month_performance as str_hotel_performance
from python.iadb import seasonality
from python.iadb.constants import Constants

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def prepared_str_hotel_compset_performance():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_ttm_performance.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file, parse_dates=["reporting_month"]
    )
    return prepared_compset_performance


def test_compute_hotel_performance_for_single_compset(
    s3_connection,
    test_bucket_name,
    prepared_str_hotel_compset_performance,
    seasonality_data,
    mocker,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )

    report_date = "2020-10"
    performance_key = f"{Constants.str_hotel_performance_base_s3_key}/{report_date}/{Constants.str_hotel_performance_file_name}"
    s3_connection.put_file_to_s3(
        RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv",
        bucket=test_bucket_name,
        key=performance_key,
    )

    prepared_df = str_hotel_performance.compute_hotel_performance()

    pd.testing.assert_frame_equal(prepared_df, prepared_str_hotel_compset_performance)


# Missing currency
# Missing group/contract/transient data
# Missing month
