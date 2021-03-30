import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner
from collections import namedtuple

import python.iadb.hotel.smith_travel_research.census.extract_str_census_data as census_loader

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


def s3_content_keys(output_folder, s3_connection, test_bucket_name):
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name, Prefix=output_folder)
    done_keys = [obj["Key"].split("/")[-1] for obj in response.get("Contents", [])]
    return done_keys


ExpectedCensusData = namedtuple("ExpectedCensusData", ["base_file_name", "tab_name", "data"])


@pytest.fixture
def base_file_names():
    base_file_names = [
        "Pipeline_Existing_UnderRenovation_Database_US_August_2020",
        "Pipeline_Existing_UnderRenovation_Database_CAN_September_2020",
    ]
    return base_file_names


@pytest.fixture
def extracted_census_data(createdon_datetime, base_file_names):
    expected_census_data = []

    for base_file_name in base_file_names:
        for tab_name in ["Existing", "Pipeline"]:
            existing_hotels_csv_file = (
                RESOURCES_DIRECTORY / f"{base_file_name}_{tab_name.lower()}.csv"
            )
            data = pd.read_csv(
                existing_hotels_csv_file,
                parse_dates=["report_date", "createdon"],
            )
            expected = ExpectedCensusData(base_file_name, tab_name, data)
            expected_census_data.append(expected)

    return expected_census_data


def test_end_to_end(
    s3_connection,
    test_bucket_name,
    extracted_census_data,
    freezer,
    createdon_datetime,
    base_file_names,
):
    freezer.move_to(createdon_datetime)

    for base_file_name in base_file_names:
        raw_data_file_name = f"{base_file_name}.xlsx"

        census_file_path = RESOURCES_DIRECTORY / raw_data_file_name
        s3_key = (
            f"investment_analyst_database/hotel_forecasting/smith_travel_research/census/"
            f"raw_data/new/{raw_data_file_name}"
        )
        s3_connection.put_file_path_to_s3(
            str(census_file_path), bucket=test_bucket_name, key=s3_key
        )

    runner = CliRunner()
    result = runner.invoke(census_loader.main, catch_exceptions=False)
    assert result.exit_code == 0

    for expected_output in extracted_census_data:
        raw_data_file_name = f"{expected_output.base_file_name}.xlsx"
        output_file_name = f"{expected_output.base_file_name}_{expected_output.tab_name}.csv"
        output_folder = (
            f"investment_analyst_database/hotel_forecasting/smith_travel_research/census/"
            f"csv_extract/{expected_output.tab_name}"
        )

        assert_s3_data_file_has_expected_data(
            s3_connection, test_bucket_name, output_folder, output_file_name, expected_output.data
        )
        assert_data_file_moved_to_done_folder(s3_connection, test_bucket_name, raw_data_file_name)


def assert_s3_data_file_has_expected_data(
    s3_connection, test_bucket_name, output_folder, output_filename, expected_data
):
    # Data have been loaded to CSV
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=f"{output_folder}/{output_filename}",
    )
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["report_date", "createdon"])
    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, expected_data)


def assert_data_file_moved_to_done_folder(s3_connection, test_bucket_name, raw_data_filename):
    # Verify raw data file was moved from "new" folder to "done" folder
    new_file_s3_key_prefix = (
        "investment_analyst_database/hotel_forecasting/smith_travel_research/census/raw_data/new"
    )
    new_keys = s3_content_keys(new_file_s3_key_prefix, s3_connection, test_bucket_name)
    assert raw_data_filename not in new_keys

    done_file_s3_key_prefix = (
        "investment_analyst_database/hotel_forecasting/smith_travel_research/census/raw_data/done"
    )
    done_keys = s3_content_keys(done_file_s3_key_prefix, s3_connection, test_bucket_name)
    assert raw_data_filename in done_keys
