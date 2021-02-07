import io
import json
import os
import pandas as pd
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Dict, Iterator, Union

from python.iadb import seasonality, utils
from python.iadb.utils import Lodging, S3Location, get_first_non_null_value

HOTEL_BEDROOM_COUNT = 0  # Hotels are considered 0-bedroom units when selecting seasonality indices
CITY_TO_CURRENCY_CSV_FILE = Path(__file__).parent / "city_currency_codes.json"
OUTPUT_COLUMNS = [
    "compset_id",
    "reporting_month",
    "city",
    "compset_bookable_days",
    "compset_booked_days",
    "compset_unadjusted_revenue_local",
    "compset_month_occupancy",
    "ttm_compset_booked_days",
    "ttm_compset_bookable_days",
    "ttm_compset_occupancy",
    "ttm_compset_unadjusted_revenue_local",
    "seasonality_index",
    "ttm_number_of_months_reporting",
    "compset_fully_adjusted_revenue_local",
    "ttm_compset_fully_adjusted_revenue_local",
    "ttm_compset_official_revenue_local",
    "ttm_compset_unadjusted_revpar_local",
    "ttm_compset_fully_adjusted_revpar_local",
    "ttm_compset_official_revpar_local",
    "ttm_compset_unadjusted_adr_local",
    "ttm_compset_fully_adjusted_adr_local",
    "ttm_compset_official_adr_local",
    "compset_group_demand",
    "compset_transient_demand",
    "compset_contract_demand",
    "compset_group_revenue_local",
    "compset_transient_revenue_local",
    "compset_contract_revenue_local",
    "local_currency",
    "compset_number_of_hotels",
    "compset_number_of_rooms",
]


class SmithTravelResearchHotelDataStore:
    base_s3_key = "investment_analyst_database/raw_hotel_data/smith_travel_research"
    file_name = "str_hotel_compset_performance.csv"
    s3_key_pattern = re.compile(re.escape(base_s3_key) + r"/\d{4}-\d{2}/" + re.escape(file_name))

    def __init__(self):
        self.s3_bucket = os.environ["S3_BUCKET"]

    @staticmethod
    def _read_from_s3(source: S3Location) -> io.BytesIO:
        buffer = io.BytesIO()
        s3 = S3Hook()
        s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

        # Rewind the buffer and read the contents
        buffer.seek(0)
        return buffer

    def pull_latest_raw_data(self) -> "SmithTravelResearchHotelData":
        s3 = S3Hook()
        s3_keys = s3.list_keys(bucket_name=self.s3_bucket, prefix=self.base_s3_key)
        hotel_performance_report_keys = [key for key in s3_keys if self.s3_key_pattern.match(key)]
        if not hotel_performance_report_keys:
            raise FileNotFoundError("Could not find any STR hotel data reports!")

        most_recent_hotel_performance_report_key = max(hotel_performance_report_keys)

        hotel_performance_source = S3Location(
            bucket=self.s3_bucket, key=most_recent_hotel_performance_report_key
        )
        buffer = self._read_from_s3(hotel_performance_source)
        return SmithTravelResearchHotelData.from_csv(buffer)


class SmithTravelResearchHotelData:
    def __init__(self, data: pd.DataFrame):
        standardized_data = self._standardize_str_compset_performance_data(data)
        self._compset_df = standardized_data

    @classmethod
    def from_csv(cls, buffer: Union[str, Path, BinaryIO]) -> "SmithTravelResearchHotelData":
        try:
            hotel_performance_data = pd.read_csv(
                buffer,
                encoding="utf-8",
                sep="\t",
                parse_dates=["Date"],
                date_parser=lambda x: pd.to_datetime(x, format="%Y%m"),
            )
            cls._validate_hotel_performance_data(hotel_performance_data)
        except ValueError as exc:
            raise ValueError("Could not parse STR hotel performance CSV data!") from exc

        return cls(data=hotel_performance_data)

    def compsets(self) -> Iterator[Lodging]:
        """Break out each hotel compset from a dataframe containing multiple compsets

        :return: An iterable consisting of each individual compset
        """
        for compset_id, compset_df in self._compset_df.groupby(by="compset_id"):
            city = str(get_first_non_null_value(compset_df, "city"))
            str_hotel_compset = Lodging(id=str(compset_id), city=city, performance=compset_df)
            yield str_hotel_compset

    @staticmethod
    def _validate_hotel_performance_data(hotel_performance_data: pd.DataFrame):
        dtypes = hotel_performance_data.dtypes
        for column_name, dtype in [
            ("SegmentName", "object"),
            ("Date", "datetime64[ns]"),
            ("Supply", "int64"),
            ("Demand", "int64"),
            ("Revenue", "int64"),
        ]:
            if dtypes.get(column_name, None) != dtype:
                raise ValueError(
                    f"Column '{column_name}' with type '{dtype}' "
                    f"not found in hotel performance data!"
                )

    @staticmethod
    def _standardize_str_compset_performance_data(
        compset_performance_data: pd.DataFrame,
    ) -> pd.DataFrame:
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
                "Currency Code": "local_currency",
                "Group Revenue": "compset_group_revenue_local",
                "Contract Revenue": "compset_contract_revenue_local",
                "Transient Revenue": "compset_transient_revenue_local",
                "Group Demand": "compset_group_demand",
                "Contract Demand": "compset_contract_demand",
                "Transient Demand": "compset_transient_demand",
            },
            inplace=True,
        )

        compset_id_parts = compset_performance_data["compset_id"].str.split("_")
        city_name = compset_id_parts.str[0]
        capitalized_city_name = city_name.str.title()
        compset_performance_data["city"] = capitalized_city_name

        return compset_performance_data


def _compute_ttm_performance_for_compset(
    compset: Lodging, all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]]
) -> pd.DataFrame:
    compset_df = compset.performance
    compset_df.set_index(["compset_id", "reporting_month"], inplace=True)

    seasonality_index_by_month = seasonality.select_seasonality_indices(
        all_seasonality_indices, city=compset.city, bedroom_count=HOTEL_BEDROOM_COUNT
    )
    compset_df["seasonality_index"] = seasonality.get_seasonality_indices(
        compset_df, seasonality_index_by_month, index_level_name="reporting_month"
    )
    compset_df["compset_fully_adjusted_revenue_local"] = (
        compset_df["compset_unadjusted_revenue_local"] / compset_df["seasonality_index"]
    )

    month_is_included = compset_df["compset_unadjusted_revenue_local"] > 0
    compset_df["ttm_number_of_months_reporting"] = utils.trailing_twelve_month(
        month_is_included.astype("int"), index_level_name="reporting_month"
    )

    compset_df["compset_month_occupancy"] = (
        compset_df["compset_booked_days"] / compset_df["compset_bookable_days"]
    )
    compset_df["ttm_compset_bookable_days"] = utils.trailing_twelve_month(
        compset_df["compset_bookable_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    compset_df["ttm_compset_booked_days"] = utils.trailing_twelve_month(
        compset_df["compset_booked_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    compset_df["ttm_compset_unadjusted_revenue_local"] = utils.trailing_twelve_month(
        compset_df["compset_unadjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    compset_df["ttm_compset_fully_adjusted_revenue_local"] = utils.trailing_twelve_month(
        compset_df["compset_fully_adjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )

    should_use_fully_adjusted = compset_df["ttm_number_of_months_reporting"] < 10
    compset_df["ttm_compset_official_revenue_local"] = (
        compset_df["ttm_compset_fully_adjusted_revenue_local"]
        .where(
            cond=should_use_fully_adjusted, other=compset_df["ttm_compset_unadjusted_revenue_local"]
        )
        .copy()
    )

    compset_df["ttm_compset_unadjusted_revpar_local"] = (
        compset_df["ttm_compset_unadjusted_revenue_local"] / compset_df["ttm_compset_bookable_days"]
    )
    compset_df["ttm_compset_fully_adjusted_revpar_local"] = (
        compset_df["ttm_compset_fully_adjusted_revenue_local"]
        / compset_df["ttm_compset_bookable_days"]
    )
    compset_df["ttm_compset_official_revpar_local"] = (
        compset_df["ttm_compset_official_revenue_local"] / compset_df["ttm_compset_bookable_days"]
    )

    compset_df["ttm_compset_unadjusted_adr_local"] = (
        compset_df["ttm_compset_unadjusted_revenue_local"] / compset_df["ttm_compset_booked_days"]
    )
    compset_df["ttm_compset_fully_adjusted_adr_local"] = (
        compset_df["ttm_compset_fully_adjusted_revenue_local"]
        / compset_df["ttm_compset_booked_days"]
    )
    compset_df["ttm_compset_official_adr_local"] = (
        compset_df["ttm_compset_official_revenue_local"] / compset_df["ttm_compset_booked_days"]
    )

    compset_df["ttm_compset_occupancy"] = (
        compset_df["ttm_compset_booked_days"] / compset_df["ttm_compset_bookable_days"]
    )

    return compset_df

    # Property details
    # - property_id varchar(50) not null
    # - address varchar(300)
    # - market varchar(100)
    # - property_name varchar(256)
    # - brand varchar(100)
    # - parent_company varchar(100)
    # - rooms number(38,0)
    # - chain_scale varchar(30)
    # - ttm_hotel_revpar float  <--- how ?

    # Additional property details
    # - latitude number(9,6)
    # - longitude number(9,6)
    # - bookingdotcom_reviews number(38,0)
    # - bookingdotcom_ratings float
    # - bookingdotcom_location_ratings float
    # - bookingdotcom_facilities_ratings float
    # - bookingdotcom_cleanliness_ratings float
    # - bookingdotcom_value_for_money_ratings float
    # - bookingdotcom_comfort_ratings float
    # - pool boolean
    # - gym boolean
    # - walk_score float
    # - bike_score float
    # - transit_score float
    # - data_source varchar(10)
    # - trulia_neighborhood_id varchar(56)
    # - trulia_neighborhood varchar(100)

    # ???
    # - tier_index float
    # - tier_adjusted_ttm_hotel_revpar float
    return pd.DataFrame


@lru_cache()
def read_city_to_currency_mapping() -> Dict[str, str]:
    with open(CITY_TO_CURRENCY_CSV_FILE, "r") as ff:
        data = json.load(ff)
    city_to_currency = data["currencies"]
    return city_to_currency


def get_currency_for_city(city: str) -> str:
    city_to_currency = read_city_to_currency_mapping()
    try:
        currency = city_to_currency[city]
    except IndexError:
        raise ValueError(f"No currency for city '{city}'")
    return currency


def _clean_compset_performance(compset: Lodging) -> None:
    compset.performance["city"] = compset.city
    compset.performance["local_currency"] = get_currency_for_city(compset.city)


def _finalize_compset_performance(compset_df) -> pd.DataFrame:
    compset_df = compset_df.reset_index(drop=False)
    compset_df = compset_df[OUTPUT_COLUMNS]
    return compset_df


def compute_hotel_compset_performance(
    hotel_data: SmithTravelResearchHotelData,
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
) -> pd.DataFrame:
    logger.info("Computing STR hotel performance")

    all_compsets = []
    for compset in hotel_data.compsets():
        _clean_compset_performance(compset)
        ttm_compset_performance = _compute_ttm_performance_for_compset(
            compset, all_seasonality_indices=all_seasonality_indices
        )
        all_compsets.append(ttm_compset_performance)
    ttm_performance = pd.concat(all_compsets).reset_index()
    finalized_ttm_performance = _finalize_compset_performance(ttm_performance)
    return finalized_ttm_performance


def main():
    seasonalities_query_results = seasonality.query_seasonality_indices()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    data_store = SmithTravelResearchHotelDataStore()
    hotel_data = data_store.pull_latest_raw_data()

    hotel_compset_performance = compute_hotel_compset_performance(
        hotel_data, all_seasonality_indices
    )


if __name__ == "__main__":
    main()
