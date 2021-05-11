import datetime
import json
import pandas as pd
import pytest
import re
from click.testing import CliRunner
from pathlib import Path

from python.iadb import queries, seasonality, utils
from python.iadb.airbnb import (
    compute_airbnb_trailing_twelve_month_performance as airbnb_performance,
)


@pytest.fixture
def mocked_airbnb_monthly_performance_location(mocker):
    def mocked_get_city_performance_location(city: str, job_run: str):
        city_results_destination = utils.S3Location(
            bucket="test-bucket",
            key=f"path/to/results/job-run/{city.lower().replace(' ', '_')}_datafile.csv",
        )
        return city_results_destination

    mocker.patch.object(
        airbnb_performance,
        "get_city_performance_location",
        side_effect=mocked_get_city_performance_location,
    )


@pytest.fixture
def current_datetime(mocker):
    dt = datetime.datetime(2020, 1, 5, 10, 45, 00)
    mocker.patch.object(utils, "get_current_utc_datetime", return_value=dt)
    return dt


def test_data_preparation_for_one_city(
    mocked_sonder_snowflake,
    seasonality_data,
    sample_neworleans_airbnb_data,
    prepared_neworleans_airbnb_data,
    configurations_customizer,
):
    expected_df = prepared_neworleans_airbnb_data
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    query = queries.get_query("airbnb monthly performance", city=city)

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=query, dataframe=sample_neworleans_airbnb_data
    )

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        all_seasonality_indices=all_seasonality_indices,
    )

    for property_id in expected_df["property_id"].unique():
        prepped = prepared_df[prepared_df["property_id"] == property_id]
        expected = expected_df[expected_df["property_id"] == property_id]
        pd.testing.assert_frame_equal(
            prepped,
            expected,
        )

    pd.testing.assert_frame_equal(prepared_df, prepared_neworleans_airbnb_data)


def test_data_preparation_skips_properties_without_seasonality_indices(
    mocked_sonder_snowflake,
    seasonality_data,
    sample_neworleans_airbnb_data,
    bad_bedroom_count_airbnb_data,
    prepared_neworleans_airbnb_data,
    caplog,
    configurations_customizer,
):
    airbnb_query_response_data = pd.concat(
        [sample_neworleans_airbnb_data, bad_bedroom_count_airbnb_data]
    )
    expected_df = prepared_neworleans_airbnb_data
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    query = queries.get_query("airbnb monthly performance", city=city)

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=query, dataframe=airbnb_query_response_data
    )

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        all_seasonality_indices=all_seasonality_indices,
    )

    message_pattern = re.compile("^Skipping .* No seasonality indices")
    matches = [
        rec
        for rec in caplog.records
        if (rec.levelname == "WARNING") and (message_pattern.match(rec.message))
    ]
    assert len(matches) == 1

    for property_id in expected_df["property_id"].unique():
        prepped = prepared_df[prepared_df["property_id"] == property_id]
        expected = expected_df[expected_df["property_id"] == property_id]
        pd.testing.assert_frame_equal(
            prepped,
            expected,
        )

    pd.testing.assert_frame_equal(prepared_df, prepared_neworleans_airbnb_data)


def test_data_preparation_fails_gracefully_if_all_properties_in_city_are_skipped(
    mocked_sonder_snowflake,
    seasonality_data,
    bad_bedroom_count_airbnb_data,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=query, dataframe=bad_bedroom_count_airbnb_data
    )

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        all_seasonality_indices=all_seasonality_indices,
    )

    assert prepared_df.empty


def test_data_preparation_raises_exception_if_monthly_performance_data_contains_duplicates(
    mocked_sonder_snowflake,
    seasonality_data,
    airbnb_data_with_duplicates,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=query, dataframe=airbnb_data_with_duplicates
    )

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    with pytest.raises(
        ValueError,
        match=re.escape("Data contain duplicate values (number of duplicates: 2)"),
    ):
        airbnb_performance.compute_airbnb_performance_for_city(
            city=city,
            configurations=configurations_customizer.configurations,
            all_seasonality_indices=all_seasonality_indices,
        )


def test_end_to_end_with_one_city(
    s3_connection,
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
    tmp_path,
    current_datetime,
    mocked_airbnb_monthly_performance_location,
):
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    output_path = tmp_path / "airbnb-performance"
    output_path.mkdir()

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    results_manifest_destination = utils.S3Location(
        bucket="test-bucket", key="path/to/results/latest_results_manifest.json"
    )
    mocker.patch.object(
        airbnb_performance,
        "get_airbnb_monthly_performance_manifest_location",
        return_value=results_manifest_destination,
    )

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city=city),
        dataframe=sample_neworleans_airbnb_data,
    )
    s3_connection.create_bucket(Bucket="test-bucket")

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main, ["--base-output-path", str(output_path)])
    assert result.exit_code == 0

    # Manifest of city results was created and contains list of results for the one city
    retrieved_manifest = s3_connection.get_object(
        Bucket=results_manifest_destination.bucket, Key=results_manifest_destination.key
    )
    results_manifest = json.loads(retrieved_manifest["Body"].read().decode("UTF-8"))
    file_name = "new_orleans-airbnb-performance.csv"
    job_run_name = f"job-run_{current_datetime.isoformat()}"
    assert results_manifest["city_results"] == [
        {"city": city, "file_name": file_name, "job_run": job_run_name}
    ]

    # Data file is present and contents are what we expect
    retrieved_city_data = s3_connection.get_object(
        Bucket="test-bucket", Key="path/to/results/job-run/new_orleans_datafile.csv"
    )
    retrieved_df = pd.read_csv(retrieved_city_data["Body"], parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_airbnb_data)


def test_end_to_end_without_writing_to_s3(
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
    temporary_current_working_directory,
):
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    mocker.patch.object(utils, "push_to_s3")

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city=city),
        dataframe=sample_neworleans_airbnb_data,
    )

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main, ["--no-s3"])
    assert result.exit_code == 0
    utils.push_to_s3.assert_not_called()


def test_end_to_end_write_to_current_working_directory(
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    temporary_current_working_directory,
    configurations_customizer,
    current_datetime,
):
    city = "New Orleans"
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = [city]
    configurations_customizer.patch(airbnb_performance)

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city=city),
        dataframe=sample_neworleans_airbnb_data,
    )

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main, ["--no-s3"])
    assert result.exit_code == 0

    # Local data file is present and contents are what we expect
    file_name = "new_orleans-airbnb-performance.csv"
    job_run_name = f"job-run_{current_datetime.isoformat()}"
    file_path = Path(job_run_name) / file_name

    retrieved_df = pd.read_csv(file_path, parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_airbnb_data)


def test_end_to_end_with_multiple_cities(
    s3_connection,
    prepared_montreal_airbnb_data,
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    sample_montreal_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
    temporary_current_working_directory,
    mocked_airbnb_monthly_performance_location,
):
    cities = ["Montreal", "New Orleans"]
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = cities
    configurations_customizer.patch(airbnb_performance)

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city="New Orleans"),
        dataframe=sample_neworleans_airbnb_data,
    )
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city="Montreal"),
        dataframe=sample_montreal_airbnb_data,
    )
    s3_connection.create_bucket(Bucket="test-bucket")

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main)
    assert result.exit_code == 0

    for formatted_city_name, prepared_data in [
        ("montreal", prepared_montreal_airbnb_data),
        ("new_orleans", prepared_neworleans_airbnb_data),
    ]:
        retrieved_city_data = s3_connection.get_object(
            Bucket="test-bucket",
            Key=f"path/to/results/job-run/{formatted_city_name}_datafile.csv",
        )
        retrieved_df = pd.read_csv(retrieved_city_data["Body"], parse_dates=["reporting_month"])

        pd.testing.assert_frame_equal(retrieved_df, prepared_data)


def test_end_to_end_gracefully_handles_city_without_seasonality_indices(
    s3_connection,
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    bad_city_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
    mocked_airbnb_monthly_performance_location,
    temporary_current_working_directory,
):
    configurations_customizer.load(airbnb_performance.CONFIGURATION_PATH)
    configurations_customizer.cities = ["New Orleans", "non-existent"]
    configurations_customizer.patch(airbnb_performance)

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    # No query is required for city="non-existent" because it will be skipped
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("airbnb monthly performance", city="New Orleans"),
        dataframe=sample_neworleans_airbnb_data,
    )
    s3_connection.create_bucket(Bucket="test-bucket")

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main)
    assert result.exit_code == 0

    retrieved = s3_connection.get_object(
        Bucket="test-bucket", Key="path/to/results/job-run/new_orleans_datafile.csv"
    )
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["reporting_month"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_airbnb_data)
