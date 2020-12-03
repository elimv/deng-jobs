import datetime

import pandas as pd
import pytest

from python.iadb import queries
from python.iadb.historical_sonder_unit_monthly_performance import (
    get_sonder_historical_monthly_performance,
    iterate_over_units,
)
from python.iadb.performance_calculation_tools import (
    get_deramped_str_revenue,
    get_deseasonalized_str_revenue,
    get_fully_adjusted_str_revenue,
    get_ramp_indices,
)
from python.iadb.seasonality import (
    get_all_seasonality_indices,
    get_seasonality_indices,
    select_seasonality_indices,
)
from python.iadb.utils import trailing_twelve_month


def test_sample_data_has_not_changed(sample_data):
    assert isinstance(sample_data, pd.DataFrame)
    assert len(sample_data) == 207


def test_get_sonder_historical_monthly_performance_returns_sorted_indices(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unsorted_data = [
        (1, datetime.datetime(2020, 1, 1), 5.5),
        (2, datetime.datetime(2020, 1, 1), 2.1),
        (2, datetime.datetime(2020, 2, 1), 6.5),
        (1, datetime.datetime(2020, 3, 1), 1.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
    ]

    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unsorted_data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    assert df.columns == ["data"]
    assert len(df) == len(unsorted_data)
    assert df.index.is_monotonic_increasing


def test_get_sonder_historical_monthly_performance_returns_dataframe_with_lowercase_column_names(
    mocked_sonder_snowflake,
):
    columns = ["UNIT_ID", "MONTH_DATE", "Data"]
    data = [
        (1, datetime.datetime(2020, 1, 1), 5.5),
        (1, datetime.datetime(2020, 2, 1), 4.3),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    assert df.columns == ["data"]
    assert df.index.names == ["unit_id", "month_date"]


def test_get_sonder_historical_monthly_performance_raises_exception_when_query_results_is_empty(
    mocked_sonder_snowflake,
):
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=[],
        row_data=[],
    )
    with pytest.raises(ValueError, match=r"^Dataframe is empty! No data returned by query"):
        get_sonder_historical_monthly_performance(mocked_sonder_snowflake)


def test_create_dataframe_raises_exception_if_index_column_is_missing(
    mocked_sonder_snowflake,
):
    columns = ["month_date", "data"]
    data = [
        (datetime.datetime(2020, 1, 1), 5.5),
        (datetime.datetime(2020, 1, 1), 2.1),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=data,
    )
    with pytest.raises(
        ValueError,
        match=r"^Could not set dataframe index! Excepted to find columns named",
    ):
        get_sonder_historical_monthly_performance(mocked_sonder_snowflake)


def test_iterate_over_units_returns_dataframe_for_each_unit(mocked_sonder_snowflake):
    columns = ["unit_id", "month_date", "data"]
    unit_1_data = [
        (1, datetime.datetime(2020, 1, 1), 5.5),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
    ]
    unit_2_data = [
        (2, datetime.datetime(2020, 1, 1), 2.1),
        (2, datetime.datetime(2020, 2, 1), 6.5),
    ]
    # Construct full dataframe
    all_units_data = unit_1_data + unit_2_data
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=all_units_data,
    )
    all_units_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    # Construct expected dataframes
    expected_dfs = [
        pd.DataFrame(data=data, columns=columns).set_index(["unit_id", "month_date"])
        for data in (unit_1_data, unit_2_data)
    ]

    unit_dfs = list(iterate_over_units(all_units_df))
    assert len(unit_dfs) == len(expected_dfs)
    for unit_df, expected_df in zip(unit_dfs, expected_dfs):
        assert isinstance(unit_df, pd.DataFrame)
        pd.testing.assert_frame_equal(unit_df, expected_df)


def test_ramp_indices_added_to_dataframe_starting_at_first_month_non_zero_str(
    monkeypatch,
    mocked_sonder_snowflake,
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.performance_calculation_tools.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "unadjusted_str"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    ramp_indices = get_ramp_indices(df, revenue_column_name="unadjusted_str")
    assert ramp_indices.to_list() == [0.0, 0.25, 0.5]


def test_ramp_indices_after_ramp_up_are_set_to_one(monkeypatch, mocked_sonder_snowflake):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.performance_calculation_tools.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "unadjusted_str"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
        (1, datetime.datetime(2020, 4, 1), 4.0),
        (1, datetime.datetime(2020, 5, 1), 5.3),
        (1, datetime.datetime(2020, 6, 1), 2.0),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    ramp_indices = get_ramp_indices(df, revenue_column_name="unadjusted_str")
    assert ramp_indices.to_list() == [0.0, 0.25, 0.5, 0.75, 1.0, 1.0]


def test_ramp_indices_are_all_zero_if_no_month_has_str_revenue(
    monkeypatch, mocked_sonder_snowflake
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.performance_calculation_tools.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "unadjusted_str"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 0.0),
        (1, datetime.datetime(2020, 3, 1), 0.0),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    ramp_indices = get_ramp_indices(df, revenue_column_name="unadjusted_str")
    assert ramp_indices.to_list() == [0.0, 0.0, 0.0]


def test_ramp_indices_start_at_first_month_if_it_has_nonzero_str_revenue(
    monkeypatch, mocked_sonder_snowflake
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.performance_calculation_tools.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "unadjusted_str"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1.4),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    ramp_indices = get_ramp_indices(df, revenue_column_name="unadjusted_str")
    assert ramp_indices.to_list() == [0.25, 0.5, 0.75]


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
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    seasonality_indices = get_seasonality_indices(unit_df, seasonality_indices)
    assert seasonality_indices.to_list() == [0.5, 0.6, 0.7]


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


def test_select_seasonality_indices_will_raise_error_if_no_seasonality_indices_and_no_alternative_allowed(
    all_seasonality_indices,
):
    with pytest.raises(
        ValueError, match="^No seasonality indices found for city='boston', bedroom_count=5;"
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


def test_select_seasonality_indices_selects_requested_bedroom_count_if_less_than_minimum_alternative_bedroom_count(
    all_seasonality_indices,
):
    seasonality_indices = select_seasonality_indices(
        all_seasonality_indices,
        city="montreal",
        bedroom_count=1,
        minimum_alternative_bedroom_count=3,
    )
    assert seasonality_indices == {1: 0.5, 2: 0.6, 3: 0.7}


def test_deramped_revenue(mocked_sonder_snowflake):
    columns = [
        "unit_id",
        "month_date",
        "unadjusted_str",
        "ramp_index",
    ]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1000, 0.8),
        (1, datetime.datetime(2020, 2, 1), 900, 0.85),
        (1, datetime.datetime(2020, 3, 1), 1200, 0.9),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    expected_deramped_str = [
        1000 / 0.8,
        900 / 0.85,
        1200 / 0.9,
    ]

    deramped_str = get_deramped_str_revenue(unit_df, revenue_column_name="unadjusted_str")
    assert deramped_str.to_list() == expected_deramped_str


def test_deseasonalized_revenue(mocked_sonder_snowflake):
    columns = [
        "unit_id",
        "month_date",
        "unadjusted_str",
        "seasonality_index",
    ]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1000, 0.5),
        (1, datetime.datetime(2020, 2, 1), 900, 0.75),
        (1, datetime.datetime(2020, 3, 1), 1200, 0.65),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    deseasonalized_str = get_deseasonalized_str_revenue(
        unit_df, revenue_column_name="unadjusted_str"
    )

    expected_deseasonalized_str = [
        1000 / 0.5,
        900 / 0.75,
        1200 / 0.65,
    ]
    assert deseasonalized_str.to_list() == expected_deseasonalized_str


def test_fully_adjusted_revenue(mocked_sonder_snowflake):
    columns = [
        "unit_id",
        "month_date",
        "unadjusted_str",
        "seasonality_index",
        "ramp_index",
    ]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1000, 0.5, 0.8),
        (1, datetime.datetime(2020, 2, 1), 900, 0.75, 0.85),
        (1, datetime.datetime(2020, 3, 1), 1200, 0.65, 0.9),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    fully_adjusted_str = get_fully_adjusted_str_revenue(
        unit_df, revenue_column_name="unadjusted_str"
    )

    expected_fully_adjusted_str = [
        1000 / (0.8 * 0.5),
        900 / (0.85 * 0.75),
        1200 / (0.9 * 0.65),
    ]
    assert fully_adjusted_str.to_list() == expected_fully_adjusted_str


def test_trailing_twelve_month_calculator_works_with_less_than_twelve_months_of_data(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1700),
        (1, datetime.datetime(2020, 2, 1), 3225),
        (1, datetime.datetime(2020, 3, 1), 4300),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    trailing_twelve_month_data = trailing_twelve_month(unit_df["data"])
    expected_data_ttm = [
        1700,
        1700 + 3225,
        1700 + 3225 + 4300,
    ]
    pd.testing.assert_index_equal(unit_df.index, trailing_twelve_month_data.index)
    assert trailing_twelve_month_data.to_list() == expected_data_ttm


def test_trailing_twelve_month_calculator_works_with_more_than_twelve_months_of_data(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1),
        (1, datetime.datetime(2020, 2, 1), 2),
        (1, datetime.datetime(2020, 3, 1), 3),
        (1, datetime.datetime(2020, 4, 1), 4),
        (1, datetime.datetime(2020, 5, 1), 5),
        (1, datetime.datetime(2020, 6, 1), 6),
        (1, datetime.datetime(2020, 7, 1), 7),
        (1, datetime.datetime(2020, 8, 1), 8),
        (1, datetime.datetime(2020, 9, 1), 9),
        (1, datetime.datetime(2020, 10, 1), 10),
        (1, datetime.datetime(2020, 11, 1), 11),
        (1, datetime.datetime(2020, 12, 1), 12),
        (1, datetime.datetime(2021, 1, 1), 13),
        (1, datetime.datetime(2021, 2, 1), 14),
        (1, datetime.datetime(2021, 3, 1), 15),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    trailing_twelve_month_data = trailing_twelve_month(unit_df["data"])
    expected_data_ttm = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 66, 78, 90, 102, 114]
    pd.testing.assert_index_equal(unit_df.index, trailing_twelve_month_data.index)
    assert trailing_twelve_month_data.to_list() == expected_data_ttm


def test_trailing_twelve_month_calculator_works_with_gaps_in_the_data(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1),
        # The entry for 2020-02-01 is deliberately missing (i.e. there is a gap)
        (1, datetime.datetime(2020, 3, 1), 3),
        (1, datetime.datetime(2020, 4, 1), 4),
        (1, datetime.datetime(2020, 5, 1), 5),
        (1, datetime.datetime(2020, 6, 1), 6),
        (1, datetime.datetime(2020, 7, 1), 7),
        (1, datetime.datetime(2020, 8, 1), 8),
        (1, datetime.datetime(2020, 9, 1), 9),
        (1, datetime.datetime(2020, 10, 1), 10),
        (1, datetime.datetime(2020, 11, 1), 11),
        (1, datetime.datetime(2020, 12, 1), 12),
        (1, datetime.datetime(2021, 1, 1), 13),
        (1, datetime.datetime(2021, 2, 1), 14),
        (1, datetime.datetime(2021, 3, 1), 15),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    trailing_twelve_month_data = trailing_twelve_month(unit_df["data"])
    expected_data_ttm = [1, 4, 8, 13, 19, 26, 34, 43, 53, 64, 76, 88, 102, 114]
    pd.testing.assert_index_equal(unit_df.index, trailing_twelve_month_data.index)
    assert trailing_twelve_month_data.to_list() == expected_data_ttm


def test_trailing_twelve_month_calculator_skips_over_gaps_in_the_data(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1700),
        # The entry for 2020-02-01 is deliberately missing (i.e. there is a gap)
        (1, datetime.datetime(2020, 3, 1), 4300),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    trailing_twelve_month_data = trailing_twelve_month(unit_df["data"])
    expected_data_ttm = [
        1700,
        1700 + 0 + 4300,
    ]
    pd.testing.assert_index_equal(unit_df.index, trailing_twelve_month_data.index)
    assert trailing_twelve_month_data.to_list() == expected_data_ttm


def test_trailing_twelve_month_calculator_selector_excludes_data_appropriately(
    mocked_sonder_snowflake,
):
    columns = ["unit_id", "month_date", "data"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1700),
        (1, datetime.datetime(2020, 2, 1), 100),
        (1, datetime.datetime(2020, 3, 1), 4300),
    ]
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder unit monthly performance"),
        column_names=columns,
        row_data=unit_data,
    )
    unit_df = get_sonder_historical_monthly_performance(mocked_sonder_snowflake)

    selector = unit_df["data"] > 100

    trailing_twelve_month_data = trailing_twelve_month(unit_df["data"], selector=selector)
    expected_data_ttm = [
        1700,
        1700,
        1700 + 4300,
    ]
    pd.testing.assert_index_equal(unit_df.index, trailing_twelve_month_data.index)
    assert trailing_twelve_month_data.to_list() == expected_data_ttm
