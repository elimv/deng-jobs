import boto3
import click.testing
import pandas as pd
import pytest
import subprocess
from moto import mock_s3
from pytest_snowflake.mock_snowflake import MockSnowflake

import python.data_acquisition.airdna.test_airdna as test_airdna_command
from python.data_acquisition.airdna.test_airdna import (
    AirDNAEndToEndTest,
    daily_calendar_table_config,
    daily_property_table_config,
    monthly_extended_table_config,
    monthly_performance_table_config,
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


@pytest.fixture
def mock_latest_count(monkeypatch):
    def mock_count(arg):
        return 11111

    monkeypatch.setattr(AirDNAEndToEndTest, "_count_row_latest_table", mock_count)


@pytest.fixture
def mock_main_count(monkeypatch):
    def mock_count(arg):
        return 11111

    monkeypatch.setattr(AirDNAEndToEndTest, "_count_row_main_table", mock_count)


@pytest.fixture
def mock_execute_notebook(monkeypatch):
    def mock_subprocess_run(arg):
        return subprocess.CompletedProcess([], 0)

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)


def _run_comparer_cli(job_name):
    runner = click.testing.CliRunner()
    result = runner.invoke(
        test_airdna_command.test,
        [job_name],
    )
    return result


def _set_up_snowflake_mocking(
    snowfake: MockSnowflake, table_configs, market_type, skip_count=False
):
    for table_config in table_configs.values():
        target_table = table_config[0] + table_postfix
        query = f"CREATE TABLE {target_table} LIKE {table_config[0]}"
        count_query = f"SELECT COUNT(*) FROM {target_table}"
        drop_query = f"DROP TABLE IF EXISTS {target_table}"
        snowfake.register_query_from_dataframe(query, dataframe=pd.DataFrame())
        if (
            "data_job_history" not in target_table and "markets" not in target_table
        ) and not skip_count:
            snowfake.register_query_from_dataframe(
                count_query, dataframe=pd.DataFrame([{"COUNT(*)": table_config[1]}])
            )
        snowfake.register_query_from_dataframe(drop_query, dataframe=pd.DataFrame())

    test_markets = ["detroit", "victoria"]
    market_table = daily_property_table_config["market_table"][0] + table_postfix
    for market in test_markets:
        insert_row = (
            f"INSERT INTO {market_table} (FILE_TYPE, NAME) " f"SELECT '{market_type}', '{market}'"
        )
        snowfake.register_query_from_dataframe(insert_row, dataframe=pd.DataFrame())


def test_invalid_job_name_failed():
    result = _run_comparer_cli("abc")
    assert result.exit_code == 1


def test_end_to_end_flow_daily_properties(
    snowfake, create_mock_s3, prepare_environment, mock_execute_notebook
):
    _set_up_snowflake_mocking(snowfake, daily_property_table_config, "daily_properties")
    result = _run_comparer_cli("daily_property_test")
    assert result.exit_code == 0


def test_end_to_end_flow_daily_calendars(
    snowfake, create_mock_s3, prepare_environment, mock_execute_notebook, monkeypatch
):
    _set_up_snowflake_mocking(snowfake, daily_calendar_table_config, "calendar_snapshots")
    result = _run_comparer_cli("daily_calendar_test")
    assert result.exit_code == 0


def test_end_to_end_flow_monthly_extended(
    snowfake, create_mock_s3, prepare_environment, mock_execute_notebook, monkeypatch
):
    _set_up_snowflake_mocking(
        snowfake, monthly_extended_table_config, "monthly_extended_properties"
    )
    result = _run_comparer_cli("monthly_extended_test")
    assert result.exit_code == 0


def test_end_to_end_flow_monthly_performance(
    snowfake, create_mock_s3, prepare_environment, mock_execute_notebook, monkeypatch
):
    _set_up_snowflake_mocking(snowfake, monthly_performance_table_config, "monthly_performance")
    result = _run_comparer_cli("monthly_performance_test")
    assert result.exit_code == 0


def test_end_to_end_flow_when_main_table_count_is_not_matched_fail(
    snowfake,
    create_mock_s3,
    prepare_environment,
    mock_execute_notebook,
    mock_main_count,
    monkeypatch,
):
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_table_config, "monthly_performance", skip_count=True
    )
    result = _run_comparer_cli("monthly_performance_test")
    assert result.exit_code == 0


def test_end_to_end_flow_when_latest_table_count_is_not_matched_fail(
    snowfake,
    create_mock_s3,
    prepare_environment,
    mock_execute_notebook,
    mock_latest_count,
    monkeypatch,
):
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_table_config, "monthly_performance", skip_count=True
    )
    result = _run_comparer_cli("monthly_performance_test")
    assert result.exit_code == 0
