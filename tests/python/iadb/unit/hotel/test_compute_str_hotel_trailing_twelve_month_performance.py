import io
import os
import pandas as pd
import pytest
from typing import IO, List

import python.iadb.hotel.data_providers.data_store
import python.iadb.hotel.data_providers.smith_travel_research
from python.iadb.constants import Constants
from python.iadb.hotel.data_providers import HotelDataProvider, construct_compset_data
from python.iadb.utils import Lodging


@pytest.fixture
def put_hotel_data(s3_connection, test_bucket_name):
    def put_hotel_data(
        *,
        report_date: str,
        headers: List[str],
        data: List[List[str]],
        file_name: str,
    ) -> None:
        base_s3_key = Constants.str_hotel_performance_base_s3_key
        performance_key = f"{base_s3_key}/raw_data/{report_date}/{file_name}"

        df = pd.DataFrame(columns=headers, data=data)

        extension = os.path.splitext(file_name)[-1]
        buffer: IO
        if extension == ".csv":
            buffer = io.StringIO()
            df.to_csv(buffer, sep="\t", index=False)
        elif extension == ".xlsx":
            buffer = io.BytesIO()
            df.to_excel(buffer, engine="openpyxl")
        else:
            raise ValueError(f"Unrecognized file extension: '{extension}")
        buffer.seek(0)
        s3_connection.put_file_to_s3(buffer, bucket=test_bucket_name, key=performance_key)

    return put_hotel_data


def test_str_hotel_data_from_data_store_provides_access_to_hotels_iterator(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-10",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )

    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    hotel_data = construct_compset_data(
        provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
    )

    assert len(list(hotel_data.hotels())) == 2


def test_str_hotel_data_from_data_store_returns_most_recent_report(
    put_hotel_data,
):
    # September 2020 upload
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-09",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )

    # October 2020 upload
    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-10",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )
    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    hotel_data = construct_compset_data(
        provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
    )

    hotel = next(hotel_data.hotels())
    assert len(hotel.performance) == 2
    assert max(hotel.performance["reporting_month"]) == pd.to_datetime("2020-10-01")


def test_str_hotel_data_from_data_store_raises_if_no_reports_found(s3_connection):
    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    with pytest.raises(FileNotFoundError, match="^Could not find any hotel data reports.*"):
        construct_compset_data(
            provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
        )


def test_str_hotel_data_from_data_store_considers_all_folders_named_like_report_dates(
    put_hotel_data,
    s3_connection,
    test_bucket_name,
):
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-09",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )

    base_s3_key = Constants.str_hotel_performance_base_s3_key
    s3_key = f"{base_s3_key}/raw_data/2020-10/memo.txt"
    s3_connection.put_string_to_s3("Just a file", bucket=test_bucket_name, key=s3_key)

    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    with pytest.raises(
        FileNotFoundError, match="^Most recent data upload '2020-10' is missing file"
    ):
        construct_compset_data(
            provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
        )


def test_str_hotel_data_from_data_store_only_considers_correctly_named_folders(
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-09",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-09",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )

    put_hotel_data(
        report_date="october-2020",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="october-2020",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )

    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    hotel_data = construct_compset_data(
        provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
    )

    hotel = next(hotel_data.hotels())
    assert len(hotel.performance) == 1
    assert max(hotel.performance["reporting_month"]) == pd.to_datetime("2020-09-01")


@pytest.mark.parametrize(
    "content",
    [
        "{'error': 'this is not csv data, it is json'}",
        "SegmentName\tDate\tthis is missing columns",
        "SegmentName\tDate\tSupply\tDemand\tRevenue\nAtlanta_001_STR\tOct2020\t100\t90\t1334",
    ],
)
def test_str_hotel_data_from_data_store_raises_if_file_incorrectly_formatted(
    s3_connection, test_bucket_name, content, put_hotel_data
):
    put_hotel_data(
        report_date="2020-10",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[["Atlanta_001_STR", "1", "Atlanta"], ["Atlanta_001_STR", "2", "Atlanta"]],
        file_name="str_compset_hotel_listing.xlsx",
    )
    base_s3_key = Constants.str_hotel_performance_base_s3_key
    key = f"{base_s3_key}/raw_data/2020-10/str_hotel_compset_performance.csv"

    s3_connection.put_string_to_s3(content=content, bucket=test_bucket_name, key=key)
    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    with pytest.raises(ValueError, match="Could not parse STR hotel performance CSV data!"):
        construct_compset_data(
            provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
        )


def test_str_hotel_data_from_data_store_raises_if_xlsx_file_incorrectly_formatted(
    s3_connection,
    test_bucket_name,
    put_hotel_data,
):
    put_hotel_data(
        report_date="2020-10",
        headers=["SegmentName", "Date", "Supply", "Demand", "Revenue"],
        data=[
            ["Atlanta_001_STR", "202009", "300", "287", "1234"],
            ["Atlanta_001_STR", "202010", "310", "245", "1055"],
        ],
        file_name="str_hotel_compset_performance.csv",
    )
    base_s3_key = Constants.str_hotel_performance_base_s3_key
    key = f"{base_s3_key}/raw_data/2020-10/str_compset_hotel_listing.xlsx"

    content = "This is not a valid XML file!"
    s3_connection.put_string_to_s3(content=content, bucket=test_bucket_name, key=key)
    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    with pytest.raises(ValueError, match="Could not parse STR hotel listing Excel file!"):
        construct_compset_data(
            provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
        )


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
        file_name="str_hotel_compset_performance.csv",
    )
    put_hotel_data(
        report_date="2020-10",
        headers=["Group Name", "CensusID", "PropCity"],
        data=[
            ["Atlanta_001_STR", "1", "Atlanta"],
            ["Atlanta_001_STR", "2", "Atlanta"],
            ["Montreal_001_STR", "3", "Montreal"],
        ],
        file_name="str_compset_hotel_listing.xlsx",
    )

    data_store = python.iadb.hotel.data_providers.data_store.HotelDataStore(
        base_s3_key=Constants.str_hotel_performance_base_s3_key
    )
    hotel_data = construct_compset_data(
        provider=HotelDataProvider.SMITH_TRAVEL_RESEARCH, data_source=data_store
    )

    hotels = hotel_data.hotels()

    expected = [("1", 2), ("2", 2), ("3", 3)]
    for hotel, (expected_hotel_id, expected_length) in zip(hotels, expected):
        assert isinstance(hotel, Lodging)
        assert hotel.id == expected_hotel_id
        assert len(hotel.performance) == expected_length
