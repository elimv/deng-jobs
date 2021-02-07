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


@pytest.fixture
def atlanta_001_str_hotel_data():
    atlanta_001_str_csv_file = RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv"
    str_hotel_data = pd.read_csv(
        atlanta_001_str_csv_file,
        sep="\t",
        parse_dates=["Date"],
        date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
    )
    return str_hotel_performance.SmithTravelResearchHotelData(data=str_hotel_data)


@pytest.fixture
def prepared_two_hotel_compset_performance():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "str_two_hotel_compset_performance.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file, parse_dates=["reporting_month"]
    )
    return prepared_compset_performance


@pytest.fixture
def two_compset_str_hotel_data():
    atlanta_001_str_csv_file = RESOURCES_DIRECTORY / "str_two_hotel_compset_raw_data.csv"
    str_hotel_data = pd.read_csv(
        atlanta_001_str_csv_file,
        sep="\t",
        parse_dates=["Date"],
        date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
    )
    return str_hotel_performance.SmithTravelResearchHotelData(data=str_hotel_data)


def test_compute_hotel_performance_for_single_compset(
    atlanta_001_str_hotel_data, prepared_str_hotel_compset_performance, seasonality_data
):
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_hotel_performance.compute_hotel_compset_performance(
        atlanta_001_str_hotel_data, all_seasonality_indices
    )

    pd.testing.assert_frame_equal(prepared_df, prepared_str_hotel_compset_performance)


def test_compute_hotel_performance_for_multiple_compsets(
    two_compset_str_hotel_data, prepared_two_hotel_compset_performance, seasonality_data
):
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_hotel_performance.compute_hotel_compset_performance(
        two_compset_str_hotel_data, all_seasonality_indices
    )

    # Don't require dtypes to be identical
    # >> some columns include NAs, which cause the column's int data to be stored as a float
    pd.testing.assert_frame_equal(
        prepared_df, prepared_two_hotel_compset_performance, check_dtype=False
    )


def test_compute_hotel_performance_fills_currency_for_city(
    atlanta_001_str_hotel_data, prepared_str_hotel_compset_performance, seasonality_data
):
    atlanta_001_str_hotel_data._compset_df["Currency Code"] = None

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_hotel_performance.compute_hotel_compset_performance(
        atlanta_001_str_hotel_data, all_seasonality_indices
    )

    pd.testing.assert_frame_equal(prepared_df, prepared_str_hotel_compset_performance)
