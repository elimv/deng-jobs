import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner

import python.iadb.hotel.smith_travel_research.extract_str_census_data as census_loader

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


def s3_content_keys(output_folder, s3_connection, test_bucket_name):
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name, Prefix=output_folder)
    done_keys = [obj["Key"].split("/")[-1] for obj in response.get("Contents", [])]
    return done_keys


@pytest.fixture
def extracted_census_data(createdon_datetime):
    csv_file = (
        RESOURCES_DIRECTORY
        / "Pipeline_Existing_UnderRenovation_Database_US_August_2020_extracted.csv"
    )
    extracted = pd.read_csv(csv_file, parse_dates=["report_date", "createdon"])

    return extracted


def test_end_to_end(
    s3_connection, test_bucket_name, extracted_census_data, freezer, createdon_datetime
):
    freezer.move_to(createdon_datetime)

    raw_data_filename = "Pipeline_Existing_UnderRenovation_Database_US_August_2020.xlsx"
    csv_data_filename = "Pipeline_Existing_UnderRenovation_Database_US_August_2020.csv"

    census_file_path = RESOURCES_DIRECTORY / raw_data_filename
    s3_key = f"{census_loader.NEW_FILE_S3_KEY_PREFIX}/{raw_data_filename}"
    s3_connection.put_file_path_to_s3(str(census_file_path), bucket=test_bucket_name, key=s3_key)

    runner = CliRunner()
    result = runner.invoke(census_loader.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Data have been loaded to CSV
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=f"{census_loader.EXTRACTED_FILE_S3_KEY_PREFIX}/{csv_data_filename}",
    )
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["report_date", "createdon"])

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, extracted_census_data)

    # Verify raw data file was moved from "new" folder to "done" folder
    new_keys = s3_content_keys(
        census_loader.NEW_FILE_S3_KEY_PREFIX, s3_connection, test_bucket_name
    )
    assert raw_data_filename not in new_keys

    done_keys = s3_content_keys(
        census_loader.DONE_FILE_S3_KEY_PREFIX, s3_connection, test_bucket_name
    )
    assert raw_data_filename in done_keys
