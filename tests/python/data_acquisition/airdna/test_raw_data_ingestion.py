import click.testing

import python.data_acquisition.airdna.raw_data_ingestion as data_ingestion


def test_command_missing_option_bucket_fail():
    database_name = "test-db-name"
    runner = click.testing.CliRunner()
    filename = "daily_calendars_import.py"
    result = runner.invoke(
        data_ingestion.main,
        [
            f"--script-to-run={filename}",
            f"--database={database_name}",
        ],
    )
    assert "Error: Missing option '--branch'" in result.output
    assert result.exit_code != 0
