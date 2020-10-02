import datetime
import pathlib
from typing import Any, Dict, List, Tuple

import pandas as pd
import pytest

from python.iadb.historical_sonder_unit_monthly_performance import (
    add_adjusted_revenues,
    add_ramp_indices,
    add_seasonality_indices,
    create_dataframe,
    get_all_seasonality_indices,
    iterate_over_units,
    add_trailing_twelve_month_bookable_days,
    add_trailing_twelve_month_fully_adjusted_str_revenue,
    add_trailing_twelve_month_unadjusted_str_revenue,
    add_trailing_twelve_month_revpar_estimate,
)

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def query_results() -> List[Dict[str, Any]]:
    csv_file = (
        RESOURCES_DIRECTORY / "historical_sonder_unit_monthly_performance_input_data.csv"
    )

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(
        csv_file,
        parse_dates=datetime_columns,
    )
    query_results = df.to_dict(orient="records")
    for record in query_results:
        for name in datetime_columns:
            record[name] = record[name].to_pydatetime()
    return query_results


def construct_query_results(
    *, column_names: List[str], row_data: List[Tuple[Any, ...]]
) -> List[Dict[str, Any]]:
    return [dict(zip(column_names, row)) for row in row_data]


def test_create_dataframe(query_results):
    df = create_dataframe(query_results)

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 37


def test_create_dataframe_returns_sorted_indices_regardless_of_input_order():
    columns = ["unit_id", "month_date", "data"]
    unsorted_data = [
        (1, datetime.datetime(2020, 1, 1), 5.5),
        (2, datetime.datetime(2020, 1, 1), 2.1),
        (2, datetime.datetime(2020, 2, 1), 6.5),
        (1, datetime.datetime(2020, 3, 1), 1.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
    ]
    unsorted_query_results = construct_query_results(
        column_names=columns, row_data=unsorted_data
    )

    df = create_dataframe(query_results=unsorted_query_results)
    assert df.columns == ["data"]
    assert len(df) == len(unsorted_query_results)
    assert df.index.is_monotonic_increasing


def test_create_dataframe_returns_dataframe_with_lowercase_column_names():
    columns = ["UNIT_ID", "MONTH_DATE", "Data"]
    data = [
        (1, datetime.datetime(2020, 1, 1), 5.5),
        (1, datetime.datetime(2020, 2, 1), 4.3),
    ]
    query_results = construct_query_results(column_names=columns, row_data=data)

    df = create_dataframe(query_results=query_results)
    assert df.columns == ["data"]
    assert df.index.names == ["unit_id", "month_date"]


def test_create_dataframe_raises_exception_when_query_results_is_empty():
    with pytest.raises(ValueError, match=r"^Query results are empty!"):
        create_dataframe(query_results=[])


def test_create_dataframe_raises_exception_if_index_column_is_missing():
    columns = ["month_date", "data"]
    data = [
        (datetime.datetime(2020, 1, 1), 5.5),
        (datetime.datetime(2020, 1, 1), 2.1),
    ]
    query_results = construct_query_results(column_names=columns, row_data=data)

    with pytest.raises(
        ValueError,
        match=r"^Could not set dataframe index! Excepted to find columns named",
    ):
        create_dataframe(query_results=query_results)


def test_iterate_over_units_returns_dataframe_for_each_unit():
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
    all_data = unit_1_data + unit_2_data
    query_results = construct_query_results(column_names=columns, row_data=all_data)
    df = create_dataframe(query_results=query_results)

    # Construct expected dataframes
    expected_dfs = []
    for unit_data in [unit_1_data, unit_2_data]:
        query_results = construct_query_results(
            column_names=columns, row_data=unit_data
        )
        expected_dfs.append(create_dataframe(query_results=query_results))

    unit_dfs = list(iterate_over_units(df))
    assert len(unit_dfs) == len(expected_dfs)
    for unit_df, expected_df in zip(unit_dfs, expected_dfs):
        assert isinstance(unit_df, pd.DataFrame)
        pd.testing.assert_frame_equal(unit_df, expected_df)


def test_ramp_indices_added_to_dataframe_starting_at_first_month_non_zero_str(
    monkeypatch,
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.historical_sonder_unit_monthly_performance.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "str_monthly_revenue_usd"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    df = create_dataframe(query_results=query_results)

    ramped_df = add_ramp_indices(df)
    assert ramped_df["ramp_index"].to_list() == [0.0, 0.25, 0.5]


def test_ramp_indices_after_ramp_up_are_set_to_one(
    monkeypatch,
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.historical_sonder_unit_monthly_performance.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "str_monthly_revenue_usd"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
        (1, datetime.datetime(2020, 4, 1), 4.0),
        (1, datetime.datetime(2020, 5, 1), 5.3),
        (1, datetime.datetime(2020, 6, 1), 2.0),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    df = create_dataframe(query_results=query_results)

    ramped_df = add_ramp_indices(df)
    assert ramped_df["ramp_index"].to_list() == [0.0, 0.25, 0.5, 0.75, 1.0, 1.0]


def test_ramp_indices_are_all_zero_if_no_month_has_str_revenue(
    monkeypatch,
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.historical_sonder_unit_monthly_performance.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "str_monthly_revenue_usd"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 0.0),
        (1, datetime.datetime(2020, 2, 1), 0.0),
        (1, datetime.datetime(2020, 3, 1), 0.0),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    df = create_dataframe(query_results=query_results)

    ramped_df = add_ramp_indices(df)
    assert ramped_df["ramp_index"].to_list() == [0.0, 0.0, 0.0]


def test_ramp_indices_start_at_first_month_if_it_has_nonzero_str_revenue(
    monkeypatch,
):
    ramp_indices = [0.25, 0.5, 0.75, 1.0]
    monkeypatch.setattr(
        "python.iadb.historical_sonder_unit_monthly_performance.RAMP_INDICES",
        ramp_indices,
    )

    columns = ["unit_id", "month_date", "str_monthly_revenue_usd"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1.4),
        (1, datetime.datetime(2020, 2, 1), 4.3),
        (1, datetime.datetime(2020, 3, 1), 1.0),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    df = create_dataframe(query_results=query_results)

    ramped_df = add_ramp_indices(df)
    assert ramped_df["ramp_index"].to_list() == [0.25, 0.5, 0.75]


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
    query_results = construct_query_results(
        column_names=columns, row_data=seasonality_data
    )
    all_seasonality_indices = get_all_seasonality_indices(query_results)

    assert len(all_seasonality_indices) == 2

    assert ("montreal", 1) in all_seasonality_indices
    assert all_seasonality_indices[("montreal", 1)] == {1: 0.5, 2: 0.6, 3: 0.7}

    assert ("boston", 3) in all_seasonality_indices
    assert all_seasonality_indices[("boston", 3)] == {1: 0.2, 2: 0.1, 3: 0.4}


def test_seasonality_indices_added_to_dataframe():
    seasonality_indices = {1: 0.5, 2: 0.6, 3: 0.7}

    columns = ["unit_id", "month_date", "city", "br_count"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), "montreal", 1),
        (1, datetime.datetime(2020, 2, 1), "montreal", 1),
        (1, datetime.datetime(2020, 3, 1), "montreal", 1),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    seasoned_unit_df = add_seasonality_indices(unit_df, seasonality_indices)
    assert "seasonality_index" in seasoned_unit_df.columns
    assert seasoned_unit_df["seasonality_index"].to_list() == [0.5, 0.6, 0.7]


def test_adjusted_revenues_are_added_to_dataframe():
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
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    adjusted_unit_df = add_adjusted_revenues(unit_df)

    assert "deramped_str" in adjusted_unit_df.columns
    assert adjusted_unit_df["deramped_str"].to_list() == [
        1000 / 0.8,
        900 / 0.85,
        1200 / 0.9,
    ]

    assert "deseasonalized_str" in adjusted_unit_df.columns
    assert adjusted_unit_df["deseasonalized_str"].to_list() == [
        1000 / 0.5,
        900 / 0.75,
        1200 / 0.65,
    ]

    assert "fully_adjusted_str" in adjusted_unit_df.columns
    assert adjusted_unit_df["fully_adjusted_str"].to_list() == [
        1000 / 0.8 / 0.5,
        900 / 0.85 / 0.75,
        1200 / 0.9 / 0.65,
    ]


def test_add_trailing_twelve_month_bookable_days_to_dataframe():
    columns = [
        "unit_id",
        "month_date",
        "bookable_days",
    ]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 2),
        (1, datetime.datetime(2020, 2, 1), 5),
        (1, datetime.datetime(2020, 3, 1), 3),
        (1, datetime.datetime(2020, 4, 1), 4),
        (1, datetime.datetime(2020, 5, 1), 7),
        (1, datetime.datetime(2020, 6, 1), 1),
        (1, datetime.datetime(2020, 7, 1), 0),
        (1, datetime.datetime(2020, 8, 1), 9),
        (1, datetime.datetime(2020, 9, 1), 3),
        (1, datetime.datetime(2020, 10, 1), 4),
        (1, datetime.datetime(2020, 11, 1), 2),
        (1, datetime.datetime(2020, 12, 1), 6),
        (1, datetime.datetime(2021, 1, 1), 8),
        (1, datetime.datetime(2021, 2, 1), 1),
        (1, datetime.datetime(2021, 3, 1), 3),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    bookable_unit_df = add_trailing_twelve_month_bookable_days(unit_df)

    expected_bookable_days_ttm = [
        2,
        7,
        10,
        14,
        21,
        22,
        22,
        31,
        34,
        38,
        40,
        46,
        52,
        48,
        48,
    ]
    assert bookable_unit_df["bookable_days_ttm"].to_list() == expected_bookable_days_ttm


def test_trailing_twelve_month_fully_adjusted_str_revenue():
    columns = ["unit_id", "month_date", "fully_adjusted_str", "bookable_days"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 175, 2),
        (1, datetime.datetime(2020, 2, 1), 3225, 15),
        (1, datetime.datetime(2020, 3, 1), 4300, 28),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    unit_df_with_revenue = add_trailing_twelve_month_fully_adjusted_str_revenue(unit_df)

    assert "fully_adjusted_str_ttm" in unit_df_with_revenue.columns
    expected_revenue = [0, 3225, 3225 + 4300]
    assert unit_df_with_revenue["fully_adjusted_str_ttm"].to_list() == expected_revenue


def test_trailing_twelve_month_unadjusted_str_revenue():
    columns = ["unit_id", "month_date", "unadjusted_str", "bookable_days"]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 1700, 20),
        (1, datetime.datetime(2020, 2, 1), 3225, 15),
        (1, datetime.datetime(2020, 3, 1), 4300, 28),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    unit_df_with_revenue = add_trailing_twelve_month_unadjusted_str_revenue(unit_df)

    assert "unadjusted_str_ttm" in unit_df_with_revenue.columns
    revenue = unit_df_with_revenue["unadjusted_str_ttm"]

    expected_revenue = [
        1700,
        (1700 + 3225),
        (1700 + 3225 + 4300),
    ]

    assert revenue.to_list() == expected_revenue


def test_select_correct_trailing_twelve_month_revpar_estimate():
    columns = [
        "unit_id",
        "month_date",
        "fully_adjusted_revpar_estimate_ttm",
        "unadjusted_revpar_estimate_ttm",
        "bookable_days",
    ]
    unit_data = [
        (1, datetime.datetime(2020, 1, 1), 70.5, 65.7, 28),
        (1, datetime.datetime(2020, 2, 1), 82.6, 71.2, 25),
        (1, datetime.datetime(2020, 3, 1), 83.1, 75.1, 30),
        (1, datetime.datetime(2020, 4, 1), 85.7, 80.7, 29),
        (1, datetime.datetime(2020, 5, 1), 79.8, 85.3, 29),
        (1, datetime.datetime(2020, 6, 1), 82.2, 95.7, 30),
        (1, datetime.datetime(2020, 7, 1), 81.0, 101.5, 31),
        (1, datetime.datetime(2020, 8, 1), 81.4, 110.4, 30),
        (1, datetime.datetime(2020, 9, 1), 82.3, 98.9, 28),
        (1, datetime.datetime(2020, 10, 1), 85.9, 84.3, 30),
        (1, datetime.datetime(2020, 11, 1), 83.7, 68.9, 28),
        (1, datetime.datetime(2020, 12, 1), 84.2, 85.6, 27),
        (1, datetime.datetime(2021, 1, 1), 84.4, 64.3, 28),
        (1, datetime.datetime(2021, 2, 1), 85.1, 74.1, 25),
        (1, datetime.datetime(2021, 3, 1), 86.3, 74.7, 27),
    ]
    query_results = construct_query_results(column_names=columns, row_data=unit_data)
    unit_df = create_dataframe(query_results=query_results)

    unit_df_with_revenue = add_trailing_twelve_month_revpar_estimate(unit_df)

    assert "revpar_estimate_ttm" in unit_df_with_revenue.columns
    revpar_estimates = unit_df_with_revenue["revpar_estimate_ttm"].to_list()
    expected_revpars = [
        70.5,
        82.6,
        83.1,
        85.7,
        79.8,
        82.2,
        81.0,
        81.4,
        82.3,
        85.9,
        68.9,
        85.6,
        64.3,
        74.1,
        74.7,
    ]
    assert revpar_estimates == expected_revpars
