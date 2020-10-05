import pathlib
from typing import Any, Dict, List

import pandas as pd
import pytest

from python.iadb.historical_sonder_unit_monthly_performance import create_dataframe

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture(autouse=True)
def config_environment(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")


@pytest.fixture
def query_results() -> List[Dict[str, Any]]:
    csv_filename = "historical_sonder_unit_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    query_results = df.to_dict(orient="records")
    for record in query_results:
        for name in datetime_columns:
            record[name] = record[name].to_pydatetime()
    return query_results


@pytest.fixture
def sample_data(query_results):
    return create_dataframe(query_results)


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
