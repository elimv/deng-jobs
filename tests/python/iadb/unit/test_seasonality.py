import datetime
import pandas as pd
import pytest
from dengbase.sonder_snowflake import SonderSnowflake

from python.iadb import queries
from python.iadb.historical_sonder_unit_monthly_performance import (
    get_sonder_historical_monthly_performance,
)
from python.iadb.seasonality import (
    get_all_seasonality_indices,
    get_seasonality_indices,
    select_seasonality_indices,
)


@pytest.fixture
def all_seasonality_indices():
    all_seasonality_indices = {
        "montreal": {1: {1: 0.5, 2: 0.6, 3: 0.7}},
        "boston": {3: {1: 0.2, 2: 0.1, 3: 0.4}},
    }
    return all_seasonality_indices


def test_select_seasonality_indices(all_seasonality_indices):
    seasonality_indices = select_seasonality_indices(
        all_seasonality_indices, city="montreal", bedroom_count=1
    )
    assert seasonality_indices == {1: 0.5, 2: 0.6, 3: 0.7}


def test_error_is_raisead_if_no_seasonality_indices_and_no_alternative_allowed(
    all_seasonality_indices,
):
    with pytest.raises(
        ValueError, match="^No seasonality indices found for city='boston', bedroom_count=5"
    ):
        select_seasonality_indices(all_seasonality_indices, city="boston", bedroom_count=5)


def test_select_seasonality_indices_will_return_alternative(all_seasonality_indices):
    seasonality_indices = select_seasonality_indices(
        all_seasonality_indices,
        city="boston",
        bedroom_count=5,
        minimum_alternative_bedroom_count=3,
    )
    assert seasonality_indices == {1: 0.2, 2: 0.1, 3: 0.4}


def test_select_seasonality_indices_will_raise_error_if_no_seasonality_indices_or_alternatives(
    all_seasonality_indices,
):
    with pytest.raises(
        ValueError, match="^No seasonality indices found for city='montreal', bedroom_count=5;"
    ):
        select_seasonality_indices(
            all_seasonality_indices,
            city="montreal",
            bedroom_count=5,
            minimum_alternative_bedroom_count=3,
        )


def test_requested_bedroom_count_is_selected_if_less_than_minimum_alternative_bedroom_count(
    all_seasonality_indices,
):
    seasonality_indices = select_seasonality_indices(
        all_seasonality_indices,
        city="montreal",
        bedroom_count=1,
        minimum_alternative_bedroom_count=3,
    )
    assert seasonality_indices == {1: 0.5, 2: 0.6, 3: 0.7}


def test_get_all_seasonality_indices_organizes_query_results_into_dict():
    columns = ["CITY", "BR_COUNT", "MONTH", "SEASONALITY_INDEX"]
    seasonality_data = [
        ("montreal", 1, 1, 0.5),
        ("montreal", 1, 2, 0.6),
        ("montreal", 1, 3, 0.7),
        ("boston", 3, 1, 0.2),
        ("boston", 3, 2, 0.1),
        ("boston", 3, 3, 0.4),
    ]
    seasonality_df = pd.DataFrame(data=seasonality_data, columns=columns)
    # Reformat seasonality_df to be consistent with what we receive from Snowflake query
    query_results = seasonality_df.to_dict(orient="records")
    all_seasonality_indices = get_all_seasonality_indices(query_results=query_results)

    assert len(all_seasonality_indices) == 2
    assert all_seasonality_indices["montreal"][1] == {1: 0.5, 2: 0.6, 3: 0.7}
    assert all_seasonality_indices["boston"][3] == {1: 0.2, 2: 0.1, 3: 0.4}


def test_seasonality_indices_added_to_dataframe(mocked_sonder_snowflake):
    seasonality_indices = {1: 0.5, 2: 0.6, 3: 0.7}

    columns = ["unit_id", "month_date", "city", "br_count"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), "montreal", 1),
        (1, datetime.datetime(2020, 2, 1), "montreal", 1),
        (1, datetime.datetime(2020, 3, 1), "montreal", 1),
    ]
    dataframe = pd.DataFrame(data=unit_data, columns=columns)

    mocked_sonder_snowflake.register_query_from_dataframe(
        query=queries.get_query("sonder unit monthly performance"), dataframe=dataframe
    )

    sonder_snowflake = SonderSnowflake()
    unit_df = get_sonder_historical_monthly_performance(sonder_snowflake)

    seasonality_indices = get_seasonality_indices(unit_df, seasonality_indices)
    assert seasonality_indices.to_list() == [0.5, 0.6, 0.7]
