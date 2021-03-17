import pandas as pd
import pathlib
import pytest

import python.iadb
import python.iadb.hotel.data_providers.smith_travel_research
from python.iadb.hotel import compute_str_hotel_trailing_twelve_month_performance as str_performance
from python.iadb.utils import load_configurations

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def hotel_walkscore_data() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_walkscore_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file, dtype={"HOTEL_ID": "str"})
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def hotel_trulia_neighborhood_data() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_trulia_neighborhood_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file, dtype={"HOTEL_ID": "str"})
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def hotel_bookingcom_ratings() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_bookingcom_ratings.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file, dtype={"HOTEL_ID": "str"})
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def str_hotel_locations() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_hotel_locations.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file, dtype={"HOTEL_ID": "str"})
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def str_hotel_room_counts() -> pd.DataFrame:
    csv_filename = "str_hotel_room_counts.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file, dtype={"HOTEL_ID": "str"})
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def augmented_atlanta_001_str_hotel_data() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_hotel_compset_augmented_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["CREATEDON", "REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def augmented_atlanta_001_str_hotel_data_with_zero_room_count_not_in_database() -> pd.DataFrame:
    csv_filename = "atlanta_001_str_hotel_compset_augmented_data_zero_room_count.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["CREATEDON", "REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def prepared_str_hotel_compset_performance():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_ttm_performance.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file,
        parse_dates=["reporting_month"],
    )
    return prepared_compset_performance


@pytest.fixture
def prepared_str_hotel_compset_performance_with_zero_room_count():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "str_hotel_compset_ttm_performance_with_zero_room_count.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file,
        parse_dates=["reporting_month"],
    )
    return prepared_compset_performance


@pytest.fixture
def prepared_str_hotel_compset_performance_with_zero_room_count_not_in_database() -> pd.DataFrame:
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY
        / "str_hotel_compset_ttm_performance_with_zero_room_count_not_in_database.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file,
        parse_dates=["reporting_month"],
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
        dtype={"Supply": "float64", "Demand": "float64", "Revenue": "float64"},
    )
    return str_hotel_data


@pytest.fixture
def hotel_listing_data():
    hotel_listing_xlsx_file = RESOURCES_DIRECTORY / "atlanta_001_hotel_listing_data.xlsx"
    hotel_listing = pd.read_excel(hotel_listing_xlsx_file, engine="openpyxl")
    return hotel_listing


@pytest.fixture
def two_hotel_listing_data():
    hotel_listing_xlsx_file = RESOURCES_DIRECTORY / "str_two_hotel_listing_data.xlsx"
    hotel_listing = pd.read_excel(hotel_listing_xlsx_file, engine="openpyxl")
    return hotel_listing


@pytest.fixture
def hotel_in_two_compsets_listing_data():
    hotel_listing_xlsx_file = RESOURCES_DIRECTORY / "str_hotel_in_two_compsets_listing_data.xlsx"
    hotel_listing = pd.read_excel(hotel_listing_xlsx_file, engine="openpyxl")
    return hotel_listing


@pytest.fixture
def atlanta_str_data(atlanta_001_str_hotel_data, hotel_listing_data):
    return python.iadb.hotel.data_providers.smith_travel_research.SmithTravelResearchCompsetData(
        compset_performance_data=atlanta_001_str_hotel_data, hotel_listing=hotel_listing_data
    )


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
def two_compset_str_hotel_data(two_hotel_listing_data):
    two_compset_data_csv_file = RESOURCES_DIRECTORY / "str_two_hotel_compset_raw_data.csv"
    str_hotel_data = pd.read_csv(
        two_compset_data_csv_file,
        sep="\t",
        parse_dates=["Date"],
        date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
    )
    return python.iadb.hotel.data_providers.smith_travel_research.SmithTravelResearchCompsetData(
        compset_performance_data=str_hotel_data, hotel_listing=two_hotel_listing_data
    )


@pytest.fixture
def hotel_in_two_compsets_str_hotel_data(hotel_in_two_compsets_listing_data):
    two_compset_data_csv_file = RESOURCES_DIRECTORY / "str_hotel_in_two_compsets_raw_data.csv"
    str_hotel_data = pd.read_csv(
        two_compset_data_csv_file,
        sep="\t",
        parse_dates=["Date"],
        date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
    )
    return python.iadb.hotel.data_providers.smith_travel_research.SmithTravelResearchCompsetData(
        compset_performance_data=str_hotel_data, hotel_listing=hotel_in_two_compsets_listing_data
    )


@pytest.fixture
def prepared_hotel_in_two_compsets_performance():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "str_hotel_in_two_compsets_performance.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file, parse_dates=["reporting_month"]
    )
    return prepared_compset_performance


@pytest.fixture
def str_configurations():
    configuration_path = (
        pathlib.Path(str_performance.__file__).parent
        / "compute_str_hotel_trailing_twelve_month_performance_configurations.yaml"
    )
    return load_configurations(configuration_path)


@pytest.fixture
def prepared_kalibri_hotel_compset_performance():
    prepared_compset_performance_csv_file = (
        RESOURCES_DIRECTORY / "kalibri_ATLGA_425_hotel_compset_performance.csv"
    )
    prepared_compset_performance = pd.read_csv(
        prepared_compset_performance_csv_file,
        parse_dates=["reporting_month"],
    )
    return prepared_compset_performance


@pytest.fixture
def augmented_atlga_425_kalibri_hotel_data() -> pd.DataFrame:
    csv_filename = "kalibri_ATLGA_425_hotel_compset_augmented_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["CREATEDON", "REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def combined_augmented_data(
    augmented_atlanta_001_str_hotel_data, augmented_atlga_425_kalibri_hotel_data
):
    combined_df = pd.concat(
        [augmented_atlanta_001_str_hotel_data, augmented_atlga_425_kalibri_hotel_data],
        ignore_index=True,
    )
    combined_df["hotel_id"] = combined_df["hotel_id"].astype("str")
    return combined_df


@pytest.fixture
def combined_augmented_data_with_zero_room_count(
    augmented_atlanta_001_str_hotel_data_with_zero_room_count_not_in_database,
    augmented_atlga_425_kalibri_hotel_data,
):
    combined_df = pd.concat(
        [
            augmented_atlanta_001_str_hotel_data_with_zero_room_count_not_in_database,
            augmented_atlga_425_kalibri_hotel_data,
        ],
        ignore_index=True,
    )
    combined_df["hotel_id"] = combined_df["hotel_id"].astype("str")
    return combined_df
