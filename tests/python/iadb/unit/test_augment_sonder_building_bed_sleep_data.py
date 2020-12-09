import pandas as pd
import pytest
import re

from python.iadb.augment_sonder_building_bed_sleep_data import get_market_names


@pytest.fixture
def market_mapping():
    market_mapping = {
        "Montréal": "Montreal",
        "Montreal": "Montreal",
        "New York": "New York",
        "New York City": "New York",
        "Roma": "Rome",
        "Rome": "Rome",
    }
    return market_mapping


def test_get_market_names_returns_markets_for_cities(market_mapping):
    df = pd.DataFrame(data={"city": ["Montreal", "New York City", "Roma", "New York"]})

    markets = get_market_names(df, market_mapping=market_mapping)

    expected_markets = pd.Series(["Montreal", "New York", "Rome", "New York"], name="market")

    pd.testing.assert_series_equal(markets, expected_markets)


def test_get_market_names_raises_error_if_city_is_missing_from_mapping(market_mapping):
    df = pd.DataFrame(
        data={"city": ["Montreal", "New York City", "Roma", "New York", "non-existent-city"]}
    )

    with pytest.raises(
        ValueError,
        match=re.escape(
            "Found 1 rows with missing markets! (Missing markets: ['non-existent-city'])"
        ),
    ):
        get_market_names(df, market_mapping=market_mapping)
