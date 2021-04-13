import io
import pandas as pd
from pathlib import Path
from typing import List, Union

from python.iadb.hotel.data_providers import HotelCompsetData
from python.iadb.hotel.market_info import get_market_info_for_compset


class KalibriCompsetData(HotelCompsetData):
    file_names = ["kalibri_hotel_compset_data.xlsx"]

    @classmethod
    def _from_files(
        cls, files: Union[List[str], List[Path], List[io.BytesIO]]
    ) -> "KalibriCompsetData":
        excel_data_file = files[0]

        try:
            hotel_performance_data = pd.read_excel(
                excel_data_file,
                engine="openpyxl",
                sheet_name="Agg Supply Data",
                parse_dates=["year_month"],
                dtype={
                    "available_room_nights": "float64",
                    "actualized_room_nights": "float64",
                    "guest_paid_revenue": "float64",
                },
                date_parser=lambda x: pd.to_datetime(x, format="%m/%d/%Y"),
            )
        except ValueError as exc:
            raise ValueError("Could not parse STR hotel performance CSV data!") from exc

        try:
            hotel_listing_data = pd.read_excel(
                excel_data_file, engine="openpyxl", sheet_name="Comp Set List"
            )
            hotel_listing_data.dropna(subset=["Comp Set"], inplace=True)
        except Exception as exc:
            raise ValueError("Could not parse STR hotel listing Excel file!") from exc

        return cls(
            compset_performance_data=hotel_performance_data, hotel_listing=hotel_listing_data
        )

    @staticmethod
    def _standardize_compset_performance_data(
        compset_performance_data: pd.DataFrame,
    ) -> pd.DataFrame:
        compset_performance_data = compset_performance_data.copy(deep=True)

        compset_performance_data.rename(
            columns={
                "available_room_nights": "compset_bookable_days",
                "actualized_room_nights": "compset_booked_days",
                "guest_paid_revenue": "compset_unadjusted_revenue_local",
                "year_month": "reporting_month",
                "kl_u_comp_set_id": "compset_id",
            },
            inplace=True,
        )
        compset_performance_data["data_source"] = "Kalibri"
        return compset_performance_data

    @staticmethod
    def _standardize_hotel_listing_data(
        hotel_listing_data: pd.DataFrame,
    ) -> pd.DataFrame:
        hotel_listing_data = hotel_listing_data.copy(deep=True)

        hotel_listing_data.rename(
            columns={
                "Comp Set": "compset_id",
                "Property ID": "hotel_id",
                "Property Name": "hotel_name",
                "Brand": "hotel_brand",
                "Parent Company": "hotel_parent_company",
                "Chain Scale": "chain_scale",
                "Address": "address",
                "City": "city",
                "Zip Code": "postal_code",
                "Longitude": "longitude",
                "Latitude": "latitude",
                "Rooms": "rooms",
            },
            inplace=True,
        )
        # Normalize city names
        hotel_listing_data["city"] = hotel_listing_data["compset_id"].apply(
            lambda compset_id: get_market_info_for_compset(compset_id).market
        )
        hotel_listing_data["local_currency"] = hotel_listing_data["compset_id"].apply(
            lambda compset_id: get_market_info_for_compset(compset_id).currency_code
        )

        # Assemble as much of the address as possible
        hotel_listing_data["postal_code"] = hotel_listing_data["postal_code"].astype("str")
        components = ["address", "city", "postal_code"]
        hotel_listing_data["address"] = hotel_listing_data[components].agg(", ".join, axis=1)
        return hotel_listing_data
