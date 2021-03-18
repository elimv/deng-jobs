import os
import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner

from python.iadb import queries, utils
from python.iadb.hotel import augment_str_hotel_data as augment_str_hotel

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture(autouse=True)
def set_current_utc_time(mocker, createdon_datetime):
    mocker.patch.object(
        augment_str_hotel, "get_current_utc_datetime", return_value=createdon_datetime
    )


@pytest.fixture
def mocked_database(
    mocked_sonder_snowflake,
    hotel_walkscore_data,
    hotel_trulia_neighborhood_data,
    hotel_bookingcom_ratings,
    str_hotel_locations,
    str_hotel_room_counts,
):
    # Register queries
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel walkscores"), df=hotel_walkscore_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel trulia neighborhood"),
        df=hotel_trulia_neighborhood_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel booking.com reviews/ratings"),
        df=hotel_bookingcom_ratings,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query(
            "smith travel research hotel locations",
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        ),
        df=str_hotel_locations,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query(
            "smith travel research hotel room counts",
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        ),
        df=str_hotel_room_counts,
    )
    return mocked_sonder_snowflake


@pytest.fixture
def mocked_database_with_missing_room_count(
    mocked_sonder_snowflake,
    hotel_walkscore_data,
    hotel_trulia_neighborhood_data,
    hotel_bookingcom_ratings,
    str_hotel_locations,
    str_hotel_room_counts,
):
    # Register queries
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel walkscores"), df=hotel_walkscore_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel trulia neighborhood"),
        df=hotel_trulia_neighborhood_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("hotel booking.com reviews/ratings"),
        df=hotel_bookingcom_ratings,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query(
            "smith travel research hotel locations",
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        ),
        df=str_hotel_locations,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query(
            "smith travel research hotel room counts",
            database=os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        ),
        df=str_hotel_room_counts[str_hotel_room_counts["hotel_id"] != "14320"],
    )
    return mocked_sonder_snowflake


@pytest.fixture
def prepared_hotel_performance_in_s3(
    s3_connection,
    prepared_str_hotel_compset_performance,
    prepared_kalibri_hotel_compset_performance,
    test_bucket_name,
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_str_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/"
        "smith_travel_research/smith-travel-research-hotel-performance.csv",
    )
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_kalibri_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/"
        "kalibri/kalibri-hotel-performance.csv",
    )


def test_end_to_end(
    mocked_database,
    s3_connection,
    test_bucket_name,
    prepared_str_hotel_compset_performance,
    prepared_kalibri_hotel_compset_performance,
    combined_augmented_data,
):

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_str_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/"
        "smith_travel_research/smith-travel-research-hotel-performance.csv",
    )
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_kalibri_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/kalibri/"
        "kalibri-hotel-performance.csv",
    )

    runner = CliRunner()
    result = runner.invoke(augment_str_hotel.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "smith-travel-research-hotel-performance-with-additional-features.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "reporting_month",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, combined_augmented_data)


def test_end_to_end_without_writing_to_s3(
    mocked_database,
    mocker,
    prepared_hotel_performance_in_s3,
):
    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(augment_str_hotel.main, ["--no-s3"], catch_exceptions=False)
    assert result.exit_code == 0

    utils.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    mocked_database,
    s3_connection,
    prepared_hotel_performance_in_s3,
    combined_augmented_data,
    tmp_path,
):
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "augmented.csv"

    runner = CliRunner()
    result = runner.invoke(
        augment_str_hotel.main,
        ["--no-s3", "--save-filename", str(output_file_path)],
    )
    assert result.exit_code == 0

    assert output_file_path.is_file()

    written_df = pd.read_csv(output_file_path, parse_dates=["reporting_month", "createdon"])
    pd.testing.assert_frame_equal(written_df, combined_augmented_data)


def test_end_to_end_read_from_local_files(
    mocked_database,
    s3_connection,
    prepared_str_hotel_compset_performance,
    augmented_atlanta_001_str_hotel_data,
    test_bucket_name,
    tmp_path,
    mocker,
):
    input_filename = RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_ttm_performance.csv"

    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "augmented.csv"

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(
        augment_str_hotel.main,
        ["--local-filename", str(input_filename), "--save-filename", str(output_file_path)],
    )
    assert result.exit_code == 0

    assert output_file_path.is_file()

    mocker.patch.object(utils, "push_to_s3")

    written_df = pd.read_csv(output_file_path, parse_dates=["reporting_month", "createdon"])
    pd.testing.assert_frame_equal(written_df, augmented_atlanta_001_str_hotel_data)


def test_end_to_end_read_from_multiple_local_files(
    mocked_database,
    s3_connection,
    prepared_str_hotel_compset_performance,
    prepared_kalibri_hotel_compset_performance,
    combined_augmented_data,
    test_bucket_name,
    tmp_path,
    mocker,
):
    input_filenames = [
        "atlanta_001_str_hotel_compset_ttm_performance.csv",
        "kalibri_ATLGA_425_hotel_compset_performance.csv",
    ]
    input_args = []
    for filename in input_filenames:
        path = RESOURCES_DIRECTORY / filename
        input_args.extend(["--local-filename", str(path)])

    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "augmented.csv"

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(
        augment_str_hotel.main,
        ["--save-filename", str(output_file_path)] + input_args,
        catch_exceptions=False,
    )
    assert result.exit_code == 0

    assert output_file_path.is_file()

    mocker.patch.object(utils, "push_to_s3")

    written_df = pd.read_csv(output_file_path, parse_dates=["reporting_month", "createdon"])
    pd.testing.assert_frame_equal(written_df, combined_augmented_data)


def test_end_to_end_replaces_zero_room_counts(
    mocked_database,
    s3_connection,
    test_bucket_name,
    prepared_str_hotel_compset_performance_with_zero_room_count,
    prepared_kalibri_hotel_compset_performance,
    combined_augmented_data,
):

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_str_hotel_compset_performance_with_zero_room_count,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/"
        "smith_travel_research/smith-travel-research-hotel-performance.csv",
    )
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_kalibri_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/kalibri/"
        "kalibri-hotel-performance.csv",
    )

    runner = CliRunner()
    result = runner.invoke(augment_str_hotel.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "smith-travel-research-hotel-performance-with-additional-features.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "reporting_month",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, combined_augmented_data)


def test_end_to_end_keeps_zero_room_counts_if_no_alternative_in_database(
    mocked_database_with_missing_room_count,
    s3_connection,
    test_bucket_name,
    prepared_str_hotel_compset_performance_with_zero_room_count,
    prepared_kalibri_hotel_compset_performance,
    combined_augmented_data_with_zero_room_count,
):

    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_str_hotel_compset_performance_with_zero_room_count,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/"
        "smith_travel_research/smith-travel-research-hotel-performance.csv",
    )
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        prepared_kalibri_hotel_compset_performance,
        bucket=test_bucket_name,
        key="investment_analyst_database/hotel_forecasting/kalibri/"
        "kalibri-hotel-performance.csv",
    )

    runner = CliRunner()
    result = runner.invoke(augment_str_hotel.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "smith-travel-research-hotel-performance-with-additional-features.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "reporting_month",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, combined_augmented_data_with_zero_room_count)
