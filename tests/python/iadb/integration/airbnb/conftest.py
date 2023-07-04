import datetime
import pandas as pd
import pathlib
import pytest
import yaml
from typing import Any, Dict, List, Union

from python.iadb import utils

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def sample_neworleans_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_neworleans_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)

    # In pandas 1.5.3 `pd.read_sql_query` returns datetimes as regular python `datetime.date`
    # objects instead of pandas `datetime64[ns]` objects, so we replicate this behaviour here.
    datetime_columns = ["REPORTING_MONTH"]
    for col in datetime_columns:
        df[col] = [datetime.date.fromisoformat(val) for val in df[col]]
    return df


@pytest.fixture
def sample_montreal_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_montreal_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)

    # In pandas 1.5.3 `pd.read_sql_query` returns datetimes as regular python `datetime.date`
    # objects instead of pandas `datetime64[ns]` objects, so we replicate this behaviour here.
    datetime_columns = ["REPORTING_MONTH"]
    for col in datetime_columns:
        df[col] = [datetime.date.fromisoformat(val) for val in df[col]]
    return df


@pytest.fixture
def bad_city_airbnb_data() -> pd.DataFrame:
    csv_filename = "bad_city_airbnb_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)

    # In pandas 1.5.3 `pd.read_sql_query` returns datetimes as regular python `datetime.date`
    # objects instead of pandas `datetime64[ns]` objects, so we replicate this behaviour here.
    datetime_columns = ["REPORTING_MONTH"]
    for col in datetime_columns:
        df[col] = [datetime.date.fromisoformat(val) for val in df[col]]
    return df


@pytest.fixture
def bad_bedroom_count_airbnb_data() -> pd.DataFrame:
    csv_filename = "bad_bedroom_count_airbnb_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)

    # In pandas 1.5.3 `pd.read_sql_query` returns datetimes as regular python `datetime.date`
    # objects instead of pandas `datetime64[ns]` objects, so we replicate this behaviour here.
    datetime_columns = ["REPORTING_MONTH"]
    for col in datetime_columns:
        df[col] = [datetime.date.fromisoformat(val) for val in df[col]]
    return df


@pytest.fixture
def airbnb_data_with_duplicates() -> pd.DataFrame:
    csv_filename = "airbnb_monthly_performance_data_with_duplicates.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)

    # In pandas 1.5.3 `pd.read_sql_query` returns datetimes as regular python `datetime.date`
    # objects instead of pandas `datetime64[ns]` objects, so we replicate this behaviour here.
    datetime_columns = ["REPORTING_MONTH"]
    for col in datetime_columns:
        df[col] = [datetime.date.fromisoformat(val) for val in df[col]]
    return df


@pytest.fixture
def prepared_neworleans_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_neworleans_results.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def augmented_neworleans_airbnb_data() -> pd.DataFrame:
    csv_filename = "augmented_airbnb_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["CREATEDON", "REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def prepared_montreal_airbnb_data() -> pd.DataFrame:
    csv_filename = "historical_airbnb_monthly_performance_montreal_results.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["REPORTING_MONTH"]
    montreal_df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    montreal_df.columns = [col.lower() for col in montreal_df.columns]
    return montreal_df


@pytest.fixture
def augmented_montreal_airbnb_data() -> pd.DataFrame:
    csv_filename = "augmented_montreal_airbnb_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["CREATEDON", "REPORTING_MONTH"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def airbnb_walkscore_data():
    csv_filename = "airbnb_walkscore_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)
    return df


@pytest.fixture
def airbnb_trulia_neighborhood_data():
    csv_filename = "airbnb_trulia_neighborhood_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)
    return df


@pytest.fixture
def airbnb_property_details():
    csv_filename = "airbnb_property_details_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)
    return df


@pytest.fixture
def airbnb_montreal_trulia_neighborhood_data():
    csv_filename = "airbnb_montreal_trulia_neighborhood_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)
    return df


@pytest.fixture
def airbnb_montreal_property_details():
    csv_filename = "airbnb_montreal_property_details_sample_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    df = pd.read_csv(csv_file)
    return df


class ConfigurationsCustomizer:
    def __init__(self, temporary_path: pathlib.Path, monkeypatch):
        self._temporary_path = temporary_path
        self.configurations: Dict[str, Any] = {}
        self._monkeypatch = monkeypatch

    def load(self, configurations_path: Union[str, pathlib.Path]) -> None:
        """Load configurations from an existing file. This is the base from which to
        modify.

        :param configurations_path: Path to the existing configuration file
        """
        self.configurations = utils.load_configurations(configurations_path)

    @property
    def cities(self):
        return self.configurations["cities"]

    @cities.setter
    def cities(self, values: List[str]):
        self.configurations["cities"] = values
        self.write()

    def write(self):
        with self._temporary_path.open("w") as ff:
            yaml.safe_dump({"configurations": self.configurations}, ff)

    def patch(self, module):
        self._monkeypatch.setattr(module, "CONFIGURATION_PATH", str(self._temporary_path))


@pytest.fixture
def configurations_customizer(monkeypatch, tmp_path) -> ConfigurationsCustomizer:
    configuration_path = tmp_path / "test_configurations.yaml"
    return ConfigurationsCustomizer(configuration_path, monkeypatch)
