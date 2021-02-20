import logging
import pandas as pd
import pytest

from python.iadb.airbnb.compute_airbnb_trailing_twelve_month_performance import (
    iterate_over_properties,
)
from python.iadb.utils import Lodging


@pytest.fixture
def incomplete_bedroom_count_airbnb_data() -> pd.DataFrame:
    df = pd.DataFrame(
        data=[
            [1, "2020-01-01", "New Orleans", 1000.0, None],
            [1, "2020-02-01", "New Orleans", 2010.0, None],
            [1, "2020-03-01", "New Orleans", 3020.0, 1],
            [1, "2020-04-01", "New Orleans", 4030.0, 1],
            [1, "2020-05-01", "New Orleans", 5040.0, 1],
            [2, "2020-01-01", "New Orleans", 1020.0, 2],
            [2, "2020-02-01", "New Orleans", 2030.0, 2],
            [2, "2020-03-01", "New Orleans", 3040.0, 2],
            [2, "2020-04-01", "New Orleans", 4050.0, 2],
            [2, "2020-05-01", "New Orleans", 5060.0, 2],
        ],
        columns=["property_id", "reporting_month", "city", "revenue", "bedroom_count"],
    )
    return df


@pytest.fixture
def airbnb_data_with_null_bedroom_count_property() -> pd.DataFrame:
    df = pd.DataFrame(
        data=[
            [1, "2020-01-01", "New Orleans", 1000.0, None],
            [1, "2020-02-01", "New Orleans", 2010.0, None],
            [1, "2020-03-01", "New Orleans", 3020.0, None],
            [1, "2020-04-01", "New Orleans", 4030.0, None],
            [1, "2020-05-01", "New Orleans", 5040.0, None],
            [2, "2020-01-01", "New Orleans", 1020.0, 2],
            [2, "2020-02-01", "New Orleans", 2030.0, 2],
            [2, "2020-03-01", "New Orleans", 3040.0, 2],
            [2, "2020-04-01", "New Orleans", 4050.0, 2],
            [2, "2020-05-01", "New Orleans", 5060.0, 2],
        ],
        columns=["property_id", "reporting_month", "city", "revenue", "bedroom_count"],
    )
    return df


def test_iterate_over_properties_yields_property_objects(incomplete_bedroom_count_airbnb_data):
    count = 0
    expected_bedroom_counts = [1, 2]
    for airbnb_property, expected_bedroom_count in zip(
        iterate_over_properties(incomplete_bedroom_count_airbnb_data), expected_bedroom_counts
    ):
        count += 1
        assert isinstance(airbnb_property, Lodging)
        assert airbnb_property.bedroom_count == expected_bedroom_count
    assert count == 2


def test_iterate_over_properties_skips_properties_without_bedroom_count(
    airbnb_data_with_null_bedroom_count_property,
    caplog,
):
    count = 0
    expected_bedroom_counts = [2]
    for airbnb_property, expected_bedroom_count in zip(
        iterate_over_properties(airbnb_data_with_null_bedroom_count_property),
        expected_bedroom_counts,
    ):
        count += 1
        assert isinstance(airbnb_property, Lodging)
        assert airbnb_property.bedroom_count == expected_bedroom_count
    assert count == 1

    expected_log_message = (
        "Skipping property (ID=1): "
        "Could not get first non-null value from dataframe for column 'bedroom_count'! "
        "No non-null values."
    )
    assert (
        "dengbase.logger.LoggingMixin",
        logging.WARN,
        expected_log_message,
    ) in caplog.record_tuples
