import io
import pandas as pd
from pathlib import Path
from typing import List, Union

from python.iadb.hotel.data_providers.base import HotelCompsetData
from python.iadb.hotel.market_info import get_market_info_by_name


class SmithTravelResearchCompsetData(HotelCompsetData):
    file_names = ["str_hotel_compset_performance.csv", "str_compset_hotel_listing.xlsx"]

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
            lambda compset_id: get_market_info_by_name(compset_id.split("_")[0]).market
        )
        hotel_listing_data["local_currency"] = hotel_listing_data["compset_id"].apply(
            lambda compset_id: get_market_info_by_name(compset_id.split("_")[0]).currency_code
        )
        return hotel_listing_data
