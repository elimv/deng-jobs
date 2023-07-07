import click.testing

from airdna.python.data_acquisition.airdna import raw_data_ingestion


def test_command_missing_option_bucket_fail(mocker):
    database_name = "test-db-name"
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    mocker.patch("airdna.python.data_acquisition.airdna.raw_data_ingestion.run_job")
    result = runner.invoke(
        raw_data_ingestion.main,
        [
            f"--script-to-run={filename}",
            f"--database={database_name}",
        ],
    )
    assert "Error: Missing option '--branch'" in result.output
    assert result.exit_code != 0


def test_command_success(mocker):
    database_name = "test-db-name"
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    mocker.patch(
        "airdna.python.data_acquisition.airdna.raw_data_ingestion.run_job", return_value=None
    )
    result = runner.invoke(
        raw_data_ingestion.main,
        [
            f"--script-to-run={filename}",
            "--branch=test_branch",
            "--data_name=test_data",
            "--bucket=test_bucket",
            f"--database={database_name}",
        ],
    )
    assert result.exit_code == 0
