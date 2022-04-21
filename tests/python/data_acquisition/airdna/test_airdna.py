import boto3
import click.testing
import pandas as pd
import pytest
from moto import mock_s3
from pytest_snowflake.mock_snowflake import MockSnowflake

import python.data_acquisition.airdna.test_airdna as test_airdna_command
from python.data_acquisition.airdna.test_airdna import (
    AirDNAEndToEndTest,
    daily_property_table_config,
    s3_bucket,
    table_postfix,
)


@pytest.fixture
def create_mock_s3():
    with mock_s3():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket=s3_bucket)
        yield s3


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "account")
    monkeypatch.setenv("SNOWFLAKE_USER", "user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")


def _mock_execute_notebook_to_do_nothing(do_nothing):
    print("_mock_execute_notebook to do nothing")


def _run_comparer_cli(job_name):
    runner = click.testing.CliRunner()
    result = runner.invoke(
        test_airdna_command.test,
        [job_name],
    )
    return result


def _set_up_snowflake_mocking(snowfake: MockSnowflake):
    for table_config in daily_property_table_config.values():
        target_table = table_config[0] + table_postfix
        query = f"CREATE TABLE {target_table} LIKE {table_config[0]}"
        count_query = f"SELECT COUNT(*) FROM {target_table}"
        drop_query = f"DROP TABLE IF EXISTS {target_table}"
        snowfake.register_query_from_dataframe(query, dataframe=pd.DataFrame())
        if "data_job_history" not in target_table and "markets" not in target_table:
            snowfake.register_query_from_dataframe(
                count_query, dataframe=pd.DataFrame([{"COUNT(*)": table_config[1]}])
            )
        snowfake.register_query_from_dataframe(drop_query, dataframe=pd.DataFrame())

    test_markets = ["detroit", "victoria"]
    market_table = daily_property_table_config["market_table"][0] + table_postfix
    for market in test_markets:
        insert_row = (
            f"INSERT INTO {market_table} (FILE_TYPE, NAME) "
            f"SELECT 'daily_properties', '{market}'"
        )
        snowfake.register_query_from_dataframe(insert_row, dataframe=pd.DataFrame())


def test_invalid_job_name_failed():
    result = _run_comparer_cli("abc")
    assert result.exit_code == 1


def test_end_to_end_flow(snowfake, create_mock_s3, prepare_environment, monkeypatch):
    _set_up_snowflake_mocking(snowfake)
    monkeypatch.setattr(
        AirDNAEndToEndTest, "execute_notebook", _mock_execute_notebook_to_do_nothing
    )
    result = _run_comparer_cli("daily_property_test")
    assert result.exit_code == 0
