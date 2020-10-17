import pathlib
from typing import Any, List, Optional, Tuple

import pandas as pd
import pytest
from dengbase.sonder_snowflake import SonderSnowflake

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture(autouse=True)
def config_environment(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")


@pytest.fixture
def sample_data() -> pd.DataFrame:
    csv_filename = "historical_sonder_unit_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def data_with_some_bad_city(sample_data) -> pd.DataFrame:
    csv_filename = "historical_sonder_unit_monthly_performance_bad_city_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return pd.concat([df, sample_data])


@pytest.fixture
def prepared_data():
    csv_filename = "historical_sonder_unit_monthly_performance_results.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        parse_dates=["month_date"],
        comment="#",
    )
    return df


@pytest.fixture
def seasonality_data():
    df = pd.read_csv(RESOURCES_DIRECTORY / "seasonality_test_data.csv")
    return df.to_dict(orient="records")


@pytest.fixture
def mocked_sonder_snowflake(mocker, monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USERNAME", "test-snowflake-user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "test-snowflake-password")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "test-snowflake-account")

    mocker.patch("snowflake.connector.connect")

    sonder_snowflake = SonderSnowflake()

    def register_query_result(
        *,
        df: Optional[pd.DataFrame] = None,
        column_names: Optional[List[str]] = None,
        row_data: Optional[List[Tuple[Any, ...]]] = None
    ):
        if df is None:
            df = pd.DataFrame(data=row_data, columns=column_names)
        mocker.patch("pandas.read_sql_query", return_value=df)

    sonder_snowflake.register = register_query_result
    yield sonder_snowflake
