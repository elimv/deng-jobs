import io
import os
import pandas as pd
import re
from dengbase.aws.s3_hook import S3Hook
from pathlib import Path
from typing import Iterator, List, Union

from python.iadb.constants import Constants
from python.iadb.hotel.market_info import get_market_info_by_name
from python.iadb.utils import Lodging, S3Location, get_first_non_null_value


class SmithTravelResearchHotelDataStore:
    base_s3_key = Constants.str_hotel_performance_base_s3_key
    s3_raw_data_folder_pattern = re.compile(re.escape(base_s3_key) + r"/raw_data/\d{4}-\d{2}")

    def __init__(self):
        self.s3_bucket = os.environ["S3_BUCKET"]
        self.s3 = S3Hook()

    def read_from_s3(self, source: S3Location) -> io.BytesIO:
        buffer = io.BytesIO()
        self.s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

        # Rewind the buffer and read the contents
        buffer.seek(0)
        return buffer

    def latest_s3_upload_keys(self, file_names: List[str]) -> List[S3Location]:
        s3_keys = self.s3.list_keys(bucket_name=self.s3_bucket, prefix=self.base_s3_key)
        folder_keys = [
            os.path.dirname(key) for key in s3_keys if self.s3_raw_data_folder_pattern.match(key)
        ]

        if not len(folder_keys):
            raise FileNotFoundError("Could not find any STR hotel data reports!")

        most_recent_upload_folder = max(folder_keys)
        for file_name in file_names:
            key = os.path.join(most_recent_upload_folder, file_name)
            if key not in s3_keys:
                folder_name = os.path.basename(most_recent_upload_folder)
                raise FileNotFoundError(
                    f"Most recent data upload '{folder_name}' is missing file '{file_name}'!"
                )
        return [
            S3Location(bucket=self.s3_bucket, key=os.path.join(most_recent_upload_folder, fn))
            for fn in file_names
        ]


class SmithTravelResearchCompsetData:
    file_names = ["str_hotel_compset_performance.csv", "str_compset_hotel_listing.xlsx"]

    def __init__(self, compset_performance_data: pd.DataFrame, hotel_listing: pd.DataFrame):
        _compset_df = self._standardize_compset_performance_data(compset_performance_data)
        _hotel_listing_df = self._standardize_hotel_listing_data(hotel_listing)

        self._performance_df = _hotel_listing_df.merge(right=_compset_df, on="compset_id")

    @classmethod
    def from_data_store(
        cls, data_store: "SmithTravelResearchHotelDataStore"
    ) -> "SmithTravelResearchCompsetData":
        s3_keys = data_store.latest_s3_upload_keys(cls.file_names)
        buffers = [data_store.read_from_s3(key) for key in s3_keys]
        return cls._from_files(buffers)

    @classmethod
    def from_local_directory(cls, path: Union[str, Path]) -> "SmithTravelResearchCompsetData":
        files = [Path(path) / filename for filename in cls.file_names]
        return cls._from_files(files)

    @classmethod
    def _from_files(
        cls, files: Union[List[str], List[Path], List[io.BytesIO]]
    ) -> "SmithTravelResearchCompsetData":
        csv_file, hotel_listing_file = files

        try:
            hotel_performance_data = pd.read_csv(
                csv_file,
                encoding="utf-8",
                sep="\t",
                parse_dates=["Date"],
                dtype={"Supply": "float64", "Demand": "float64", "Revenue": "float64"},
                date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
            )
            cls._validate_hotel_performance_data(hotel_performance_data)
        except ValueError as exc:
            raise ValueError("Could not parse STR hotel performance CSV data!") from exc

        try:
            hotel_listing_data = pd.read_excel(hotel_listing_file, engine="openpyxl")
        except Exception as exc:
            raise ValueError("Could not parse STR hotel listing Excel file!") from exc

        return cls(
            compset_performance_data=hotel_performance_data, hotel_listing=hotel_listing_data
        )

    def hotels(self) -> Iterator[Lodging]:
        """Break out each hotel from a dataframe containing multiple hotels

        :return: An iterable consisting of each individual hotel
        """
        for hotel_id, hotel_df in self._performance_df.groupby(by="hotel_id"):
            city = str(get_first_non_null_value(hotel_df, "city"))
            hotel = Lodging(id=str(hotel_id), city=city, performance=hotel_df)
            yield hotel

    @staticmethod
    def _validate_hotel_performance_data(hotel_performance_data: pd.DataFrame):
        dtypes = hotel_performance_data.dtypes
        for column_name, dtype in [
            ("SegmentName", "object"),
            ("Date", "datetime64[ns]"),
            ("Supply", "float64"),
            ("Demand", "float64"),
            ("Revenue", "float64"),
        ]:
            if dtypes.get(column_name, None) != dtype:
                raise ValueError(
                    f"Column '{column_name}' with type '{dtype}' "
                    f"not found in hotel performance data!"
                )

    @staticmethod
    def _standardize_compset_performance_data(
        compset_performance_data: pd.DataFrame,
    ) -> pd.DataFrame:
        compset_performance_data = compset_performance_data.copy(deep=True)

        compset_performance_data.drop(
            columns=[
                "Census Props",
                "Census Rooms",
                "Revenue USD",
                "Contract Revenue USD",
                "Transient Revenue USD",
                "Group Revenue USD",
            ],
            inplace=True,
            errors="ignore",
        )

        compset_performance_data.rename(
            columns={
                "Supply": "compset_bookable_days",
                "Demand": "compset_booked_days",
                "Revenue": "compset_unadjusted_revenue_local",
                "Sample Rooms": "compset_number_of_rooms",
                "Sample Props": "compset_number_of_hotels",
                "Date": "reporting_month",
                "SegmentName": "compset_id",
                "Currency Code": "currency_code",
                "Group Revenue": "compset_group_revenue_local",
                "Contract Revenue": "compset_contract_revenue_local",
                "Transient Revenue": "compset_transient_revenue_local",
                "Group Demand": "compset_group_demand",
                "Contract Demand": "compset_contract_demand",
                "Transient Demand": "compset_transient_demand",
            },
            inplace=True,
        )
        compset_performance_data["data_source"] = "Smith Travel Research"
        return compset_performance_data

    @staticmethod
    def _standardize_hotel_listing_data(
        hotel_listing_data: pd.DataFrame,
    ) -> pd.DataFrame:
        hotel_listing_data = hotel_listing_data.copy(deep=True)

        date_columns = list(hotel_listing_data.filter(regex="^[0-9]{6}$", axis="columns").columns)
        columns_to_drop = date_columns + ["PropAffDate", "PropOpenDate", "PropCity"]

        hotel_listing_data.drop(
            columns=columns_to_drop,
            inplace=True,
            errors="ignore",
        )

        hotel_listing_data.rename(
            columns={
                "Group Name": "compset_id",
                "CensusID": "hotel_id",
                "PropName": "hotel_name",
                "PropClass": "chain_scale",
                "PropState": "state",
                "PropZip": "postal_code",
                "PropRooms": "rooms",
            },
            inplace=True,
        )

        hotel_listing_data["city"] = hotel_listing_data["compset_id"].apply(
            lambda compset_id: get_market_info_by_name(compset_id.split("_")[0]).city
        )
        hotel_listing_data["local_currency"] = hotel_listing_data["compset_id"].apply(
            lambda compset_id: get_market_info_by_name(compset_id.split("_")[0]).currency_code
        )
        return hotel_listing_data
