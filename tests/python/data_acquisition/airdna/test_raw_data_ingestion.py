import click.testing
import os
import pytest
from dengbase.databricks_hook import DatabricksHook

import python.data_acquisition.airdna.raw_data_ingestion as data_ingestion


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("AIRDNA_SNOWFLAKE_USER", "account")
    monkeypatch.setenv("AIRDNA_SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("DATABRICKS_LOGIN", "password")
    monkeypatch.setenv("DATABRICKS_PASSWORD", "password")
    monkeypatch.setenv("DATABRICKS_TOKEN", "token")


@pytest.fixture
def delete_airdna_snowflake_user_environment(monkeypatch):
    monkeypatch.delenv("AIRDNA_SNOWFLAKE_USER")


@pytest.fixture
def mock_submit_run_on_cluster_like(monkeypatch):
    def _do_nothing(
        arg, script_file, cluster_name, init_script, libs, existing_cluster, parameters
    ):
        return 0

    monkeypatch.setattr(DatabricksHook, "submit_run_on_cluster_like", _do_nothing)


@pytest.fixture
def mock_job_run(monkeypatch):
    def _job_do_nothing(filename: str, environment: str):
        return 0

    monkeypatch.setattr(data_ingestion, "run_job", _job_do_nothing)


def test_run_job_success(mock_submit_run_on_cluster_like):
    filename = "daily_calendars_import.txt"
    data_ingestion.run_job(filename, "dev")
    filename = filename.replace(".txt", ".py")
    assert os.path.exists(f"/tmp/{filename}")


def test_run_job_missing_environment_variable_failed(delete_airdna_snowflake_user_environment):
    filename = "daily_calendars_import.txt"
    with pytest.raises(ValueError):
        data_ingestion.run_job(filename, "dev")


def test_run_job_fail(mock_submit_run_on_cluster_like):
    filename = "not_exist_file.txt"
    with pytest.raises(FileNotFoundError):
        data_ingestion.run_job(filename, "dev")
        filename = filename.replace(".txt", ".py")
        assert not os.path.exists(f"/tmp/{filename}")


def test_command(mock_job_run):
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.txt"
    result = runner.invoke(
        data_ingestion.main,
        [filename, "dev"],
    )
    assert result.exit_code == 0
