import boto3
import click.testing
import pandas as pd
import pytest
import re
import snowflake.connector.pandas_tools as pandas_tools
import subprocess
from moto import mock_s3
from pytest_snowflake.mock_snowflake import MockSnowflake
from typing import Dict

import python.data_acquisition.airdna.test_airdna_command as test_airdna_command
from python.data_acquisition.airdna import queries
from python.data_acquisition.airdna.airdna_end_to_end_test import (
    AIRDNA_RUNNER_ROLE,
    DATE_MATCH_PATTERN,
    S3_ARCHIVE_PRIFIX,
    S3_BUCKET,
    SOURCE_DATABASE,
    TEST_MARKETS,
    AirDNAEndToEndTest,
)
from python.data_acquisition.airdna.test_airdna_command import (
    daily_calendar_config,
    daily_property_config,
    get_test_database_name,
    monthly_extended_config,
    monthly_performance_config,
)


@pytest.fixture
def create_mock_s3():
    with mock_s3():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket=S3_BUCKET)
        yield s3


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "account")
    monkeypatch.setenv("SNOWFLAKE_USER", "user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("AIRDNA_TEST_SNOWFLAKE_USER", "your_email")


@pytest.fixture
def mock_execute_py_file(mocker):
    mocker.patch.object(subprocess, "run")


@pytest.fixture
def mock_run_raise_exception(monkeypatch):
    def mock_run_raise_exception(arg):
        raise ValueError("This is mock error")

    monkeypatch.setattr(AirDNAEndToEndTest, "execute_py_file", mock_run_raise_exception)


@pytest.fixture
def mock_insert_to_latest_table(mocker):
    mocker.patch.object(pandas_tools, "write_pandas")


def _upload_archive_file(my_mock_s3, tmp_dir, file_names, file_type):
    source_file = tmp_dir / "source.txt"
    source_file.write_text("testing content")
    for file in file_names:
        result = re.search(DATE_MATCH_PATTERN, file)
        date = result["date"]
        object_name = f"{S3_ARCHIVE_PRIFIX}/{file_type}/{date}/{file}"
        my_mock_s3.upload_file(source_file.as_posix(), S3_BUCKET, object_name)


def _run_test_cli(job_name: str):
    runner = click.testing.CliRunner()
    result = runner.invoke(
        test_airdna_command.test,
        [job_name, "test_branch"],
    )
    return result


def _set_up_snowflake_mocking_on_validation_rules(
    snowfake: MockSnowflake, database_name: str, configs: Dict, fail_flag=False
):
    for validate in configs["validations"]:
        expected = validate["expected"]
        schema = validate["schema"]
        table_name = validate["table_name"]
        if fail_flag:
            expected = 9999999
        params = {"target": f"{database_name}.{schema}.{table_name}"}
        snowfake.register_query_from_dataframe(
            validate["sql"],
            params=params,
            dataframe=pd.DataFrame(data=[{"CNT": expected}]),
        )


def _set_up_snowflake_mocking(
    snowfake: MockSnowflake, configs: Dict, market_type: str, database_name: str
):
    params = {"database_name": database_name}
    snowfake.register_query_from_dataframe(
        queries.create_db_sql, params=params, dataframe=pd.DataFrame()
    )
    snowfake.register_query_from_dataframe(
        queries.create_airdna_schema_sql, dataframe=pd.DataFrame()
    )
    snowfake.register_query_from_dataframe(
        queries.create_airdna_monitoring_schema_sql, dataframe=pd.DataFrame()
    )
    role_params = {"role_name": AIRDNA_RUNNER_ROLE, **params}
    snowfake.register_query_from_dataframe(
        queries.grant_sql, params=role_params, dataframe=pd.DataFrame()
    )
    snowfake.register_query_from_dataframe(
        queries.drop_db_sql, params=params, dataframe=pd.DataFrame()
    )
    for key in configs["tables"]:
        target_table = configs["tables"][key].format(database_name=database_name)
        source_table = configs["tables"][key].format(database_name=SOURCE_DATABASE)
        query = "CREATE TABLE IDENTIFIER(%(target)s) LIKE IDENTIFIER(%(source)s)"
        params = {"target": target_table, "source": source_table}
        snowfake.register_query_from_dataframe(query, params=params, dataframe=pd.DataFrame())

    market_table = configs["tables"]["market_table"].format(database_name=database_name)
    for market in TEST_MARKETS:
        insert_row = (
            f"INSERT INTO {market_table} (FILE_TYPE, NAME) " f"SELECT '{market_type}', '{market}'"
        )
        snowfake.register_query_from_dataframe(insert_row, dataframe=pd.DataFrame())


def test_invalid_job_name_failed():
    result = _run_test_cli("abc")
    assert "'abc' is not one of" in result.output
    assert result.exit_code != 0


def test_end_to_end_flow_daily_properties(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(snowfake, daily_property_config, "daily_properties", database_name)
    _set_up_snowflake_mocking_on_validation_rules(snowfake, database_name, daily_property_config)
    _upload_archive_file(
        create_mock_s3,
        tmp_path,
        [
            "sonder_detroit_property_extended_2022-04-18.csv",
            "sonder_victoria_property_extended_2022-04-18.csv",
            "sonder_orangecounty_property_extended_2022-10-02.csv",
        ],
        "daily_properties_new",
    )
    result = _run_test_cli("daily_property")
    assert result.exit_code == 0


def test_end_to_end_flow_daily_calendars(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(snowfake, daily_calendar_config, "calendar_snapshots", database_name)
    _set_up_snowflake_mocking_on_validation_rules(snowfake, database_name, daily_calendar_config)
    _upload_archive_file(
        create_mock_s3,
        tmp_path,
        ["sonder_detroit_forward_2022-04-18.csv", "sonder_victoria_forward_2022-04-18.csv"],
        "daily_calendars_new",
    )
    result = _run_test_cli("daily_calendar")
    assert result.exit_code == 0


def test_end_to_end_flow_monthly_extended(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(
        snowfake, monthly_extended_config, "monthly_extended_properties", database_name
    )
    _set_up_snowflake_mocking_on_validation_rules(snowfake, database_name, monthly_extended_config)
    _upload_archive_file(
        create_mock_s3,
        tmp_path,
        ["Canada-victoria_1Month_Property_Extended_Match_2022-03-17.csv"],
        "monthly_extended_properties",
    )
    result = _run_test_cli("monthly_extended")
    assert result.exit_code == 0


def test_end_to_end_flow_monthly_performance(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_config, "monthly_performance", database_name
    )
    _set_up_snowflake_mocking_on_validation_rules(
        snowfake, database_name, monthly_performance_config
    )
    _upload_archive_file(
        create_mock_s3,
        tmp_path,
        ["Canada-victoria_1Month_Monthly_Match_2022-03-17.csv"],
        "monthly_performance",
    )
    result = _run_test_cli("monthly_performance")
    assert result.exit_code == 0


def test_end_to_end_flow_when_all_validation_failed(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_config, "monthly_performance", database_name
    )
    _set_up_snowflake_mocking_on_validation_rules(
        snowfake,
        database_name,
        monthly_performance_config,
        fail_flag=True,
    )
    _upload_archive_file(
        create_mock_s3,
        tmp_path,
        ["Canada-victoria_1Month_Monthly_Match_2022-03-17.csv"],
        "monthly_performance",
    )
    result = _run_test_cli("monthly_performance")
    assert result.exit_code == 4


def test_end_to_end_flow_when_prepare_environment_raise_exception_failed(
    snowfake,
    create_mock_s3,
    mock_run_raise_exception,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_config, "monthly_performance", database_name
    )
    _run_test_cli("monthly_performance")


def test_end_to_end_flow_when_all_s3_validation_failed(
    snowfake,
    create_mock_s3,
    tmp_path,
    mock_execute_py_file,
    mock_insert_to_latest_table,
):
    database_name = get_test_database_name()
    _set_up_snowflake_mocking(
        snowfake, monthly_performance_config, "monthly_performance", database_name
    )
    _set_up_snowflake_mocking_on_validation_rules(
        snowfake,
        database_name,
        monthly_performance_config,
    )
    result = _run_test_cli("monthly_performance")
    assert result.exit_code != 0
