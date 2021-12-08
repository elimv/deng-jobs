import json
import pandas as pd
import pathlib
import pytest
import unittest.mock
from click.testing import CliRunner
from pytest_snowflake.mock_snowflake import MockSnowflake
from typing import List, Union

from python.pipedrive import address_lookup, queries
from python.pipedrive.geocode import GoogleGeocodeResult

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture(autouse=True)
def configure_environment(monkeypatch):
    monkeypatch.setenv("PIPEDRIVE_TO_SALESFORCE_MIGRATION_GEOCODING_API_KEY", "api-key")


@pytest.fixture
def persons_in_need_of_address_parsing_dataframe():
    df = pd.read_csv(RESOURCES_DIRECTORY / "persons_in_need_of_address_parsing.csv")
    return df


@pytest.fixture
def persons_in_need_of_address_parsing_geocode_results() -> List[GoogleGeocodeResult]:
    geocode_results_json = (
        RESOURCES_DIRECTORY / "persons_in_need_of_address_parsing_geocode_results.json"
    )
    with open(geocode_results_json, "r") as ff:
        data = json.load(ff)
    return [GoogleGeocodeResult(**response["results"][0]) for response in data["geocode_results"]]


@pytest.fixture
def mock_persons_in_need_of_address_parsing(
    mocked_sonder_snowflake: MockSnowflake,
    persons_in_need_of_address_parsing_csv,
    persons_in_need_of_address_parsing_geocode_results,
    mocker,
):
    def set_up_mocking(database: str):
        return persons_in_need_of_address_parsing_geocode_results

    return set_up_mocking


class TestAddressLookupCreate:
    @pytest.mark.parametrize(
        "environment,database",
        [
            ("production", "SALESFORCE_MIGRATION"),
            ("staging", "SALESFORCE_MIGRATION_STAGE"),
            ("development", "SALESFORCE_MIGRATION_DEV"),
        ],
    )
    def test_address_lookup_database_table_is_created_in_correct_database(
        self, mocked_sonder_snowflake: MockSnowflake, environment, database
    ):
        mocked_sonder_snowflake.allow_non_registered_queries = True

        runner = CliRunner()

        result = runner.invoke(address_lookup.entrypoint, ["create", "--environment", environment])

        assert result.exit_code == 0

        table = f"{database}.PIPEDRIVE_UTILS.PERSON_ADDRESS_LOOKUP"
        expected_query_fragment = "CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)"

        create_table_queries_and_params = [
            (query, params) for (query, params) in mocked_sonder_snowflake.queries_executed
        ]
        assert len(create_table_queries_and_params) == 1
        create_table_query, create_table_params = create_table_queries_and_params[0]
        assert expected_query_fragment in create_table_query
        assert table == create_table_params

    def test_address_lookup_raises_if_environment_specified_is_not_recognized(
        self,
        mocked_sonder_snowflake: MockSnowflake,
    ):
        runner = CliRunner()
        result = runner.invoke(
            address_lookup.entrypoint, ["create", "--environment", "not-valid-environment"]
        )
        assert result.exit_code != 0
        assert len(mocked_sonder_snowflake.queries_executed) == 0


class TestAddressLookupUpdate:
    @pytest.mark.parametrize(
        "environment,database",
        [
            ("production", "SALESFORCE_MIGRATION"),
            ("staging", "SALESFORCE_MIGRATION_STAGE"),
            ("development", "SALESFORCE_MIGRATION_DEV"),
        ],
    )
    def test_address_lookup_inserts_address_components_for_person_objects(
        self,
        mocked_sonder_snowflake: MockSnowflake,
        persons_in_need_of_address_parsing_dataframe,
        persons_in_need_of_address_parsing_geocode_results: List[GoogleGeocodeResult],
        mocker,
        environment,
        database,
    ):
        mocked_sonder_snowflake.allow_non_registered_queries = True

        mocked_sonder_snowflake.register_query_from_dataframe(
            query=queries.PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL,
            dataframe=persons_in_need_of_address_parsing_dataframe,
            params=f"{database}.PIPEDRIVE_UTILS.PERSON_ADDRESS_LOOKUP",
        )

        # Mock Google Geocoder
        mocked_geocoder = unittest.mock.MagicMock()
        mocked_geocoder.geocode.side_effect = persons_in_need_of_address_parsing_geocode_results
        mocker.patch.object(address_lookup, "GoogleGeocoder", return_value=mocked_geocoder)

        runner = CliRunner()
        result = runner.invoke(
            address_lookup.entrypoint,
            ["update", "--environment", environment],
            catch_exceptions=False,
        )
        assert result.exit_code == 0

        insert_queries_and_params = [
            (query, params)
            for (query, params) in mocked_sonder_snowflake.queries_executed
            if query.strip().startswith("INSERT INTO")
        ]

        assert len(insert_queries_and_params) == len(persons_in_need_of_address_parsing_dataframe)

        rows = (row for (label, row) in persons_in_need_of_address_parsing_dataframe.iterrows())
        for (query, params), geocode_result, dataframe_row in zip(
            insert_queries_and_params,
            persons_in_need_of_address_parsing_geocode_results,
            rows,
        ):
            assert dataframe_row.person_id == params["person_id"]
            assert geocode_result.formatted_address == params["full_address"]
            assert geocode_result.as_json() == params["parsed_address"]
            assert geocode_result.premise == params["premise"]
            assert geocode_result.building_number == params["building_number"]
            assert geocode_result.street == params["street"]
            assert geocode_result.city == params["city"]
            assert geocode_result.state == params["state"]
            assert geocode_result.country == params["country"]
            assert geocode_result.postal_code == params["postal_code"]

    def test_address_lookup_skips_person_objects_if_geocoding_results_in_an_error(
        self,
        mocked_sonder_snowflake: MockSnowflake,
        persons_in_need_of_address_parsing_dataframe,
        persons_in_need_of_address_parsing_geocode_results: List[GoogleGeocodeResult],
        mocker,
    ):
        mocked_sonder_snowflake.allow_non_registered_queries = True

        mocked_sonder_snowflake.register_query_from_dataframe(
            query=queries.PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL,
            dataframe=persons_in_need_of_address_parsing_dataframe,
            params="SALESFORCE_MIGRATION_STAGE.PIPEDRIVE_UTILS.PERSON_ADDRESS_LOOKUP",
        )

        # Mock Google Geocoder
        mocked_geocoder = unittest.mock.MagicMock()

        num_valid = 1
        num_errors = len(persons_in_need_of_address_parsing_geocode_results) - num_valid
        side_effects: List[Union[Exception, GoogleGeocodeResult]] = [Exception()] * num_errors
        side_effects.extend(persons_in_need_of_address_parsing_geocode_results[-num_valid:])

        mocked_geocoder.geocode.side_effect = side_effects
        mocker.patch.object(address_lookup, "GoogleGeocoder", return_value=mocked_geocoder)

        runner = CliRunner()
        result = runner.invoke(
            address_lookup.entrypoint,
            ["update", "--environment", "staging"],
            catch_exceptions=False,
        )
        assert result.exit_code == 0

        insert_queries_and_params = [
            (query, params)
            for (query, params) in mocked_sonder_snowflake.queries_executed
            if query.strip().startswith("INSERT INTO")
        ]

        assert len(insert_queries_and_params) == 1

        assert (
            insert_queries_and_params[0][1]["person_id"]
            == persons_in_need_of_address_parsing_dataframe.iloc[-1]["person_id"]
        )

    def test_address_lookup_raises_if_environment_specified_is_not_recognized(
        self,
        mocked_sonder_snowflake: MockSnowflake,
    ):
        runner = CliRunner()
        result = runner.invoke(
            address_lookup.entrypoint, ["update", "--environment", "not-valid-environment"]
        )
        assert result.exit_code != 0
        assert len(mocked_sonder_snowflake.queries_executed) == 0
