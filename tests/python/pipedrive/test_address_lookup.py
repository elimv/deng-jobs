import pytest
from click.testing import CliRunner
from pytest_snowflake.mock_snowflake import MockSnowflake

from python.pipedrive import address_lookup


@pytest.mark.parametrize(
    "environment,database",
    [
        ("production", "SALESFORCE_MIGRATION"),
        ("staging", "SALESFORCE_MIGRATION_STAGE"),
        ("development", "SALESFORCE_MIGRATION_DEV"),
    ],
)
def test_address_lookup_database_table_is_created_in_correct_database(
    mocked_sonder_snowflake: MockSnowflake, environment, database
):
    mocked_sonder_snowflake.allow_non_registered_queries = True

    runner = CliRunner()

    result = runner.invoke(address_lookup.entrypoint, ["create", "--environment", environment])

    assert result.exit_code == 0

    table = f"{database}.PIPEDRIVE.PERSON_ADDRESS_LOOKUP"
    expected_query_fragment = "CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)"

    create_table_queries_and_params = [
        (query, params) for (query, params) in mocked_sonder_snowflake.queries_executed
    ]
    assert len(create_table_queries_and_params) == 1
    create_table_query, create_table_params = create_table_queries_and_params[0]
    assert expected_query_fragment in create_table_query
    assert table == create_table_params


def test_address_lookup_raises_if_environment_specified_is_not_recognized(
    mocked_sonder_snowflake: MockSnowflake,
):
    runner = CliRunner()
    result = runner.invoke(
        address_lookup.entrypoint, ["create", "--environment", "not-valid-environment"]
    )
    assert result.exit_code != 0
    assert len(mocked_sonder_snowflake.queries_executed) == 0
