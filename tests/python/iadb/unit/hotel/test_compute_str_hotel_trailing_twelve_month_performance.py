import pandas as pd
import pytest
from typing import List, Optional

from python.iadb.hotel import (
    compute_str_hotel_trailing_twelve_month_performance as str_hotel_performance,
)
from python.iadb.utils import Lodging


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
            file_name = str_hotel_performance.SmithTravelResearchHotelDataStore.file_name

        base_s3_key = str_hotel_performance.SmithTravelResearchHotelDataStore.base_s3_key
        performance_key = f"{base_s3_key}/{report_date}/{file_name}"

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

    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    assert isinstance(hotel_data, str_hotel_performance.SmithTravelResearchHotelData)
    assert len(list(hotel_data.compsets())) == 1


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
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    compset = next(hotel_data.compsets())
    assert len(compset.performance) == 2
    assert max(compset.performance["reporting_month"]) == pd.to_datetime("2020-10-01")


def test_read_latest_str_hotel_data_raises_if_no_reports_found(s3_connection):
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    with pytest.raises(FileNotFoundError, match="Could not find any STR hotel data reports!"):
        data_store.pull_latest_raw_data()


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
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    compset = next(hotel_data.compsets())
    assert len(compset.performance) == 1
    assert max(compset.performance["reporting_month"]) == pd.to_datetime("2020-09-01")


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
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    compset = next(hotel_data.compsets())
    assert len(compset.performance) == 1
    assert max(compset.performance["reporting_month"]) == pd.to_datetime("2020-09-01")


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
    base_s3_key = str_hotel_performance.SmithTravelResearchHotelDataStore.base_s3_key
    file_name = str_hotel_performance.SmithTravelResearchHotelDataStore.file_name
    key = f"{base_s3_key}/2020-10/{file_name}"

    s3_connection.put_string_to_s3(content=content, bucket=test_bucket_name, key=key)
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    with pytest.raises(ValueError, match="Could not parse STR hotel performance CSV data!"):
        data_store.pull_latest_raw_data()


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
    data_store = str_hotel_performance.SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    compsets = hotel_data.compsets()

    expected = [("Atlanta_001_STR", 2), ("Montreal_001_STR", 3)]
    for compset, (expected_name, expected_length) in zip(compsets, expected):
        assert isinstance(compset, Lodging)
        assert compset.id == expected_name
        assert len(compset.performance) == expected_length
