import pandas as pd
import pathlib
import pytest
import re
import yaml
from click.testing import CliRunner
from typing import Any, Dict, List

from python.iadb import queries, seasonality, utils
from python.iadb.airbnb import (
    compute_airbnb_trailing_twelve_month_performance as airbnb_performance,
)
from python.iadb.airbnb.compute_airbnb_trailing_twelve_month_performance import CONFIGURATION_PATH

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent.parent / "resources" / "airbnb"


class ConfigurationsCustomizer:
    def __init__(self, temporary_path: pathlib.Path):
        self._temporary_path = temporary_path
        self.configurations = utils.load_configurations(CONFIGURATION_PATH)

    @property
    def cities(self):
        return self.configurations["cities"]

    @cities.setter
    def cities(self, values: List[str]):
        self.configurations["cities"] = values
        self.write()

    def write(self):
        with self._temporary_path.open("w") as ff:
            yaml.safe_dump({"configurations": self.configurations}, ff)


@pytest.fixture
def sample_neworleans_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_neworleans_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def sample_montreal_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_montreal_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def bad_city_airbnb_data() -> pd.DataFrame:
    csv_filename = "bad_city_airbnb_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def bad_bedroom_count_airbnb_data() -> pd.DataFrame:
    csv_filename = "bad_bedroom_count_airbnb_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def prepared_neworleans_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_neworleans_results.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def prepared_neworleans_and_montreal_airbnb_data(prepared_neworleans_airbnb_data) -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_montreal_results.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE"]
    montreal_df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    montreal_df.columns = [col.lower() for col in montreal_df.columns]
    twocity_df = pd.concat([montreal_df, prepared_neworleans_airbnb_data], ignore_index=True)
    return twocity_df


@pytest.fixture
def configurations_customizer(monkeypatch, tmp_path) -> ConfigurationsCustomizer:
    configuration_path = tmp_path / "test_configurations.yaml"
    monkeypatch.setattr(airbnb_performance, "CONFIGURATION_PATH", str(configuration_path))
    return ConfigurationsCustomizer(configuration_path)


def test_data_preparation_for_one_city(
    mocked_sonder_snowflake,
    seasonality_data,
    sample_neworleans_airbnb_data,
    prepared_neworleans_airbnb_data,
    configurations_customizer,
):
    expected_df = prepared_neworleans_airbnb_data
    city = "New Orleans"
    configurations_customizer.cities = [city]

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register(query=query, df=sample_neworleans_airbnb_data)

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        bedroom_count_to_seasonality_indices=all_seasonality_indices[city],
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
    configurations_customizer.cities = [city]

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register(query=query, df=airbnb_query_response_data)

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        bedroom_count_to_seasonality_indices=all_seasonality_indices[city],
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
    configurations_customizer.cities = [city]

    query = queries.get_query("airbnb monthly performance", city=city)
    mocked_sonder_snowflake.register(query=query, df=bad_bedroom_count_airbnb_data)

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonality_data)
    prepared_df = airbnb_performance.compute_airbnb_performance_for_city(
        city=city,
        configurations=configurations_customizer.configurations,
        bedroom_count_to_seasonality_indices=all_seasonality_indices[city],
    )

    assert prepared_df.empty


def test_end_to_end(
    s3_connection,
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.cities = [city]

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    destination = utils.S3Location(bucket="test-bucket", key="path/to/datafile.csv")
    mocker.patch.object(
        airbnb_performance,
        "get_destination",
        return_value=destination,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city=city),
        df=sample_neworleans_airbnb_data,
    )
    s3_connection.create_bucket(Bucket=destination.bucket)

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main)
    assert result.exit_code == 0

    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_airbnb_data)


def test_end_to_end_without_writing_to_s3(
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.cities = [city]

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    mocker.patch.object(utils, "push_to_s3")

    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city=city),
        df=sample_neworleans_airbnb_data,
    )

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main, ["--no-s3"])
    assert result.exit_code == 0
    utils.push_to_s3.assert_not_called()


def test_end_to_end_save_local(
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    tmp_path,
    configurations_customizer,
):
    city = "New Orleans"
    configurations_customizer.cities = [city]

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_file_path = output_dir / "performance.csv"

    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city=city),
        df=sample_neworleans_airbnb_data,
    )

    runner = CliRunner()
    result = runner.invoke(
        airbnb_performance.main,
        ["--no-s3", "--save-filename", str(output_file_path)],
    )
    assert result.exit_code == 0
    assert output_file_path.is_file()
    written_df = pd.read_csv(output_file_path, parse_dates=["month_date"])
    pd.testing.assert_frame_equal(written_df, prepared_neworleans_airbnb_data)


def test_end_to_end_with_multiple_cities(
    s3_connection,
    prepared_neworleans_and_montreal_airbnb_data,
    sample_neworleans_airbnb_data,
    sample_montreal_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
):
    configurations_customizer.cities = ["Montreal", "New Orleans"]

    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    destination = utils.S3Location(bucket="test-bucket", key="path/to/datafile.csv")
    mocker.patch.object(
        airbnb_performance,
        "get_destination",
        return_value=destination,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city="New Orleans"),
        df=sample_neworleans_airbnb_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city="Montreal"),
        df=sample_montreal_airbnb_data,
    )
    s3_connection.create_bucket(Bucket=destination.bucket)

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main)
    assert result.exit_code == 0

    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_and_montreal_airbnb_data)


def test_end_to_end_gracefully_handles_city_without_seasonality_indices(
    s3_connection,
    prepared_neworleans_airbnb_data,
    sample_neworleans_airbnb_data,
    bad_city_airbnb_data,
    mocked_sonder_snowflake,
    mocker,
    seasonality_data,
    configurations_customizer,
):
    configurations_customizer.cities = ["New Orleans", "non-existent"]
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    destination = utils.S3Location(bucket="test-bucket", key="path/to/datafile.csv")
    mocker.patch.object(
        airbnb_performance,
        "get_destination",
        return_value=destination,
    )
    # No query is required for city="non-existent" because it will be skipped
    mocked_sonder_snowflake.register(
        query=queries.get_query("airbnb monthly performance", city="New Orleans"),
        df=sample_neworleans_airbnb_data,
    )
    s3_connection.create_bucket(Bucket=destination.bucket)

    runner = CliRunner()
    result = runner.invoke(airbnb_performance.main)
    assert result.exit_code == 0

    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_neworleans_airbnb_data)
