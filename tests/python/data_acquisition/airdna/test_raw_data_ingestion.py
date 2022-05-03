import click.testing
import pytest
from dengbase.databricks_hook import DatabricksHook

import python.data_acquisition.airdna.raw_data_ingestion as data_ingestion
from python.data_acquisition.airdna.airdna_end_to_end_test import (
    database_name,
    s3_bucket,
    table_suffix,
)


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", "account")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("DATABRICKS_LOGIN", "password")
    monkeypatch.setenv("DATABRICKS_PASSWORD", "password")
    monkeypatch.setenv("DATABRICKS_TOKEN", "token")


@pytest.fixture
def delete_airdna_snowflake_user_environment(monkeypatch):
    monkeypatch.delenv("SNOWFLAKE_USER", raising=False)


@pytest.fixture
def mock_submit_run_on_cluster_like(monkeypatch):
    def _do_nothing(
        arg, script_file, cluster_name, init_script, libs, existing_cluster, parameters
    ):
        return 0

    monkeypatch.setattr(DatabricksHook, "submit_run_on_cluster_like", _do_nothing)


def test_run_job_success(mock_submit_run_on_cluster_like):
    filename = "daily_calendars_import.py"
    data_ingestion.run_job(filename, s3_bucket, table_suffix, database_name)


def test_run_job_missing_environment_variable_failed(delete_airdna_snowflake_user_environment):
    filename = "daily_calendars_import.py"
    with pytest.raises(ValueError):
        data_ingestion.run_job(filename, s3_bucket, table_suffix, database_name)


def test_run_job_fail(mock_submit_run_on_cluster_like):
    filename = "not_exist_file.py"
    with pytest.raises(FileNotFoundError):
        data_ingestion.run_job(filename, s3_bucket, table_suffix, database_name)


def test_command_success(mock_submit_run_on_cluster_like):
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    result = runner.invoke(
        data_ingestion.main,
        [
            f"--script-to-run={filename}",
            f"--bucket={s3_bucket}",
            f"--database={database_name}",
            f"--table-suffix={table_suffix}",
            "--dev",
        ],
    )
    assert result.exit_code == 0


def test_command_missing_option_bucket_fail(mock_submit_run_on_cluster_like):
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    result = runner.invoke(
        data_ingestion.main,
        [
            f"--script-to-run={filename}",
            f"--database={database_name}",
        ],
    )
    assert "Error: Missing option '--bucket'" in result.output
    assert result.exit_code != 0


def test_command_table_suffix_provided_with_no_dev_flag_fail(mock_submit_run_on_cluster_like):
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    result = runner.invoke(
        data_ingestion.main,
        [
            f"--script-to-run={filename}",
            f"--bucket={s3_bucket}",
            f"--database={database_name}",
            f"--table-suffix={table_suffix}",
            "--no-dev",
        ],
    )
    assert result.exit_code != 0
