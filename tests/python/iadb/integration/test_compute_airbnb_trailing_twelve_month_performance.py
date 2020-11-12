import json
import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner

from python.iadb.airbnb import compute_airbnb_trailing_twelve_month_performance as airbnb_ttm

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent.parent / "resources" / "airbnb"


@pytest.fixture
def set_up_environment(monkeypatch):
    with open(RESOURCES_DIRECTORY / "credentials.json", "r") as ff:
        data = json.load(ff)
    credentials = data["airflow_etl"]

    monkeypatch.setenv("SNOWFLAKE_USER", credentials["user"])
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", credentials["password"])
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", credentials["account"])
    monkeypatch.setenv("SNOWFLAKE_DATABASE", credentials["database"])


@pytest.fixture
def kissimmee_output_data() -> pd.DataFrame:
    csv_filename = "Kissimmee_airbnb_forecasting.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["reporting_month", "property_report_date"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.mark.usefixtures("set_up_environment")
def test_end_to_end(kissimmee_output_data, tmp_path):
    save_filename = tmp_path / "airbnb_ttm_performance.csv"

    runner = CliRunner()
    result = runner.invoke(
        airbnb_ttm.main, ["--save-filename", str(save_filename)], catch_exceptions=False
    )

    assert result.exit_code == 0
    assert save_filename.is_file()

    written_df = pd.read_csv(save_filename, parse_dates=["reporting_month", "property_report_date"])
    pd.testing.assert_frame_equal(written_df, kissimmee_output_data)
