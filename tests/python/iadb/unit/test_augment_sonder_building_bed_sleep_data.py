import pandas as pd
import pytest
import re

from python.iadb.augment_sonder_building_bed_sleep_data import extract_columns, get_market_names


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


def test_extract_columns_properly_aligns_data():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    extracted_columns = extract_columns(
        building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
    )

    expected_extracted_columns = pd.DataFrame(
        columns=["score_1", "score_3"], data=[[1.1, 3.1], [1.2, 3.2], [1.1, 3.1]]
    )

    pd.testing.assert_frame_equal(extracted_columns, expected_extracted_columns)


def test_extract_columns_fills_with_none_if_building_has_no_match_in_additional_data():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [3, "2020-10-01", "London"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    extracted_columns = extract_columns(
        building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
    )

    expected_extracted_columns = pd.DataFrame(
        columns=["score_1", "score_3"], data=[[1.1, 3.1], [1.2, 3.2], [None, None], [1.1, 3.1]]
    )

    pd.testing.assert_frame_equal(extracted_columns, expected_extracted_columns)


def test_extract_columns_raises_error_if_additional_data_join_on_column_has_duplicates():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [3, "2020-10-01", "London"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1], [1, 10.1, 12.1, 13.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    with pytest.raises(ValueError):
        extract_columns(
            building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
        )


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
