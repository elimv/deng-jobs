import pandas as pd
import pytest
from typing import List, Optional

from python.iadb.airbnb.compute_airbnb_trailing_twelve_month_performance import Lodging
from python.iadb.constants import Constants
from python.iadb.hotel import (
    compute_str_hotel_trailing_twelve_month_performance as str_hotel_performance,
)


@pytest.fixture
def put_hotel_data(s3_connection, test_bucket_name):
    def put_hotel_data(
        *,
        report_date: str,
        headers: List[str],
        data: List[List[str]],
        file_name: Optional[str] = None,
    ):
        if file_name is None:
            file_name = Constants.str_hotel_performance_file_name

        performance_key = f"{Constants.str_hotel_performance_base_s3_key}/{report_date}/{file_name}"

        rows = [headers] + data
        content = "\n".join(["\t".join(row) for row in rows])
        s3_connection.put_string_to_s3(content, bucket=test_bucket_name, key=performance_key)

    return put_hotel_data


def test_read_latest_str_hotel_data_from_s3_returns_compset_performance_dataframe(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
    )
    hotel_performance_data = str_hotel_performance.read_latest_str_hotel_data_from_s3()

    assert isinstance(hotel_performance_data, pd.DataFrame)
    for column_name, dtype in [
        ("SegmentName", "object"),
        ("Date", "datetime64[ns]"),
        ("Supply", "int64"),
        ("Demand", "int64"),
        ("Revenue", "int64"),
    ]:
        assert hotel_performance_data[column_name].dtype == dtype


def test_read_latest_str_hotel_data_from_s3_returns_most_recent_report(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
    )

    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
    )
    hotel_performance_data = str_hotel_performance.read_latest_str_hotel_data_from_s3()

    assert len(hotel_performance_data) == 2
    assert max(hotel_performance_data["Date"]) == pd.to_datetime("2020-10-01")


def test_read_latest_str_hotel_data_raises_if_no_reports_found(s3_connection):
    with pytest.raises(FileNotFoundError, match="Could not find any STR hotel data reports!"):
        str_hotel_performance.read_latest_str_hotel_data_from_s3()


def test_read_latest_str_hotel_data_only_considers_folders_containing_correctly_named_object(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
    )

    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
        file_name="bad-file-name.csv",
    )
    hotel_performance_data = str_hotel_performance.read_latest_str_hotel_data_from_s3()

    assert len(hotel_performance_data) == 1
    assert max(hotel_performance_data["Date"]) == pd.to_datetime("2020-09-01")


def test_read_latest_str_hotel_data_only_considers_correctly_named_folders(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
    )

    put_hotel_data(
        report_date="october-2020",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
    )
    hotel_performance_data = str_hotel_performance.read_latest_str_hotel_data_from_s3()

    assert len(hotel_performance_data) == 1
    assert max(hotel_performance_data["Date"]) == pd.to_datetime("2020-09-01")


@pytest.mark.parametrize(
    "content",
    [
        "{'error': 'this is not csv data, it is json'}",
        "SegmentName\tDate\tthis is missing columns",
        "SegmentName\tDate\tSupply\tDemand\tRevenue\nAtlanta_001_STR\t202010\t100.5\t90\t1334",
        "SegmentName\tDate\tSupply\tDemand\tRevenue\nAtlanta_001_STR\tOct2020\t100\t90\t1334",
    ],
)
def test_read_latest_str_hotel_data_raises_if_file_incorrectly_formatted(
    s3_connection, test_bucket_name, content
):
    key = (
        f"{Constants.str_hotel_performance_base_s3_key}/"
        f"2020-10/{Constants.str_hotel_performance_file_name}"
    )

    s3_connection.put_string_to_s3(content=content, bucket=test_bucket_name, key=key)
    with pytest.raises(ValueError, match="Could not parse STR hotel performance CSV data!"):
        str_hotel_performance.read_latest_str_hotel_data_from_s3()


def test_iterate_over_compsets_returns_one_lodging_object_for_each_compset(put_hotel_data):
    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
            ["Montreal_001_STR", "202008", "310", "285", "1200"],
            ["Montreal_001_STR", "202009", "300", "260", "1050"],
            ["Montreal_001_STR", "202010", "310", "190", "850"],
        ],
    )
    hotel_performance_data = str_hotel_performance.read_latest_str_hotel_data_from_s3()

    compsets = str_hotel_performance.iterate_over_compsets(hotel_performance_data)

    expected = [("Atlanta_001_STR", 2), ("Montreal_001_STR", 3)]
    for compset, (expected_name, expected_length) in zip(compsets, expected):
        assert isinstance(compset, Lodging)
        assert compset.id == expected_name
        assert len(compset.performance) == expected_length
