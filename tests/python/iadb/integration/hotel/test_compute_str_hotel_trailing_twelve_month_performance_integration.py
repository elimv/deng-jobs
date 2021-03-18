import pandas as pd
import pathlib
import pytest
import shutil
from click.testing import CliRunner

import python.iadb.hotel.compute_str_hotel_trailing_twelve_month_performance as str_performance
import python.iadb.hotel.data_providers.data_store
import python.iadb.hotel.market_info
from python.iadb import seasonality, utils
from python.iadb.constants import Constants

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def configuration_path():
    configuration_path = (
        pathlib.Path(str_performance.__file__).parent
        / "compute_str_hotel_trailing_twelve_month_performance_configurations.yaml"
    )
    return str(configuration_path)


def test_compute_hotel_performance_for_single_compset(
    atlanta_str_data, prepared_str_hotel_compset_performance, seasonality_data, str_configurations
):
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_performance.compute_hotel_performance(
        atlanta_str_data, all_seasonality_indices, str_configurations
    )

    pd.testing.assert_frame_equal(prepared_df, prepared_str_hotel_compset_performance)


def test_compute_hotel_performance_for_multiple_compsets(
    two_compset_str_hotel_data,
    prepared_two_hotel_compset_performance,
    seasonality_data,
    str_configurations,
):
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_performance.compute_hotel_performance(
        two_compset_str_hotel_data, all_seasonality_indices, str_configurations
    )

    # Don't require dtypes to be identical
    # >> some columns include NAs, which cause the column's int data to be stored as a float
    pd.testing.assert_frame_equal(
        prepared_df, prepared_two_hotel_compset_performance, check_dtype=False
    )


def test_compute_hotel_performance_when_hotel_is_in_multiple_compsets(
    hotel_in_two_compsets_str_hotel_data,
    prepared_hotel_in_two_compsets_performance,
    seasonality_data,
    str_configurations,
):
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_performance.compute_hotel_performance(
        hotel_in_two_compsets_str_hotel_data, all_seasonality_indices, str_configurations
    )

    # Don't require dtypes to be identical
    # >> some columns include NAs, which cause the column's int data to be stored as a float
    pd.testing.assert_frame_equal(
        prepared_df, prepared_hotel_in_two_compsets_performance, check_dtype=False
    )


def test_compute_hotel_performance_fills_currency_for_city(
    atlanta_str_data, prepared_str_hotel_compset_performance, seasonality_data, str_configurations
):
    atlanta_str_data._performance_df["Currency Code"] = None

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)

    prepared_df = str_performance.compute_hotel_performance(
        atlanta_str_data, all_seasonality_indices, str_configurations
    )

    pd.testing.assert_frame_equal(prepared_df, prepared_str_hotel_compset_performance)


def test_get_market_info_for_compset_raises_if_no_information_if_compset_matches_no_markets(
    atlanta_str_data,
):
    compset_name = "Not-A-City"
    with pytest.raises(ValueError, match=f"No information for compset '{compset_name}'"):
        python.iadb.hotel.market_info.get_market_info_for_compset(compset_name)


def test_end_to_end(
    s3_connection,
    mocker,
    atlanta_001_str_hotel_data,
    prepared_str_hotel_compset_performance,
    configuration_path,
    seasonality_data,
    test_bucket_name,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    s3_connection.create_bucket(Bucket=test_bucket_name)

    base_s3_key = Constants.str_hotel_performance_base_s3_key

    key = f"{base_s3_key}/raw_data/2020-10/str_hotel_compset_performance.csv"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    key = f"{base_s3_key}/raw_data/2020-10/str_compset_hotel_listing.xlsx"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_hotel_listing_data.xlsx"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    runner = CliRunner()
    result = runner.invoke(str_performance.main, ["--config-file", configuration_path])
    assert result.exit_code == 0

    # Data file is present and contents are what we expect
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "smith-travel-research-hotel-performance.csv",
    )
    retrieved_df = pd.read_csv(retrieved_data["Body"], parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(retrieved_df, prepared_str_hotel_compset_performance)


def test_end_to_end_without_writing_to_s3(
    s3_connection,
    mocker,
    atlanta_001_str_hotel_data,
    prepared_str_hotel_compset_performance,
    configuration_path,
    seasonality_data,
    test_bucket_name,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    s3_connection.create_bucket(Bucket=test_bucket_name)

    base_s3_key = Constants.str_hotel_performance_base_s3_key

    key = f"{base_s3_key}/raw_data/2020-10/str_hotel_compset_performance.csv"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    key = f"{base_s3_key}/raw_data/2020-10/str_compset_hotel_listing.xlsx"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_hotel_listing_data.xlsx"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    mocker.patch.object(utils, "push_to_s3")

    runner = CliRunner()
    result = runner.invoke(
        str_performance.main,
        ["--no-s3", "--config-file", configuration_path],
        catch_exceptions=False,
    )
    assert result.exit_code == 0

    utils.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    s3_connection,
    mocker,
    atlanta_001_str_hotel_data,
    prepared_str_hotel_compset_performance,
    configuration_path,
    seasonality_data,
    test_bucket_name,
    tmp_path,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )

    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "performance.csv"

    s3_connection.create_bucket(Bucket=test_bucket_name)

    base_s3_key = Constants.str_hotel_performance_base_s3_key

    key = f"{base_s3_key}/raw_data/2020-10/str_hotel_compset_performance.csv"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    key = f"{base_s3_key}/raw_data/2020-10/str_compset_hotel_listing.xlsx"
    test_file_path = RESOURCES_DIRECTORY / "atlanta_001_hotel_listing_data.xlsx"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    runner = CliRunner()
    result = runner.invoke(
        str_performance.main,
        ["--save-filename", str(output_file_path), "--config-file", configuration_path],
        catch_exceptions=False,
    )
    assert result.exit_code == 0

    assert output_file_path.is_file()

    written_df = pd.read_csv(output_file_path, parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(written_df, prepared_str_hotel_compset_performance)


def test_end_to_end_read_from_local_files(
    mocker,
    atlanta_001_str_hotel_data,
    prepared_str_hotel_compset_performance,
    configuration_path,
    seasonality_data,
    test_bucket_name,
    tmp_path,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    mocker.patch.object(utils, "push_to_s3")

    input_path = tmp_path / "input"
    input_path.mkdir()
    shutil.copy(
        RESOURCES_DIRECTORY / "atlanta_001_str_hotel_compset_raw_data.csv",
        input_path / "str_hotel_compset_performance.csv",
    )
    shutil.copy(
        RESOURCES_DIRECTORY / "atlanta_001_hotel_listing_data.xlsx",
        input_path / "str_compset_hotel_listing.xlsx",
    )

    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "performance.csv"

    runner = CliRunner()
    result = runner.invoke(
        str_performance.main,
        [
            "--local-input-path",
            str(input_path),
            "--save-filename",
            str(output_file_path),
            "--config-file",
            configuration_path,
        ],
        catch_exceptions=False,
    )
    assert result.exit_code == 0

    # Upload results to S3 is disabled when reading local files
    utils.push_to_s3.assert_not_called()

    # Ensure results are correct
    assert output_file_path.is_file()

    written_df = pd.read_csv(output_file_path, parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(written_df, prepared_str_hotel_compset_performance)
