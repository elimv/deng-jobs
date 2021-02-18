import click
import io
import json
import os
import pandas as pd
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel
from typing import IO, Dict, Iterator, List, Optional, Union

from python.iadb import seasonality, utils
from python.iadb.constants import Constants
from python.iadb.seasonality import select_seasonality_indices
from python.iadb.utils import Lodging, S3Location, get_first_non_null_value

HOTEL_BEDROOM_COUNT = 0  # Hotels are considered 0-bedroom units when selecting seasonality indices
MARKET_INFORMATION_JSON_FILE = Path(__file__).parent / "market_information.json"
OUTPUT_COLUMNS = [
    "hotel_id",
    "compset_id",
    "hotel_name",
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
    "data_source",
]


class MarketInformation(BaseModel):
    smith_travel_research_name: str
    city: str
    currency_code: str


class MarketCatalog(BaseModel):
    markets: List[MarketInformation]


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
        columns_to_drop = date_columns + ["PropAffDate", "PropOpenDate", "PropRooms", "PropCity"]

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


def _compute_hotel_ttm_performance(
    hotel: Lodging, seasonality_indices: Dict[int, float]
) -> pd.DataFrame:
    performance_df = hotel.performance
    performance_df.set_index(["hotel_id", "reporting_month"], inplace=True)

    performance_df["seasonality_index"] = seasonality.get_seasonality_indices(
        performance_df, seasonality_indices, index_level_name="reporting_month"
    )
    performance_df["compset_fully_adjusted_revenue_local"] = (
        performance_df["compset_unadjusted_revenue_local"] / performance_df["seasonality_index"]
    )

    month_is_included = performance_df["compset_unadjusted_revenue_local"] > 0
    performance_df["ttm_number_of_months_reporting"] = utils.trailing_twelve_month(
        month_is_included.astype("int"), index_level_name="reporting_month"
    )

    performance_df["compset_month_occupancy"] = (
        performance_df["compset_booked_days"] / performance_df["compset_bookable_days"]
    )
    performance_df["ttm_compset_bookable_days"] = utils.trailing_twelve_month(
        performance_df["compset_bookable_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_booked_days"] = utils.trailing_twelve_month(
        performance_df["compset_booked_days"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_unadjusted_revenue_local"] = utils.trailing_twelve_month(
        performance_df["compset_unadjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )
    performance_df["ttm_compset_fully_adjusted_revenue_local"] = utils.trailing_twelve_month(
        performance_df["compset_fully_adjusted_revenue_local"],
        index_level_name="reporting_month",
        selector=month_is_included,
    )

    should_use_fully_adjusted = performance_df["ttm_number_of_months_reporting"] < 10
    performance_df["ttm_compset_official_revenue_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        .where(
            cond=should_use_fully_adjusted,
            other=performance_df["ttm_compset_unadjusted_revenue_local"],
        )
        .copy()
    )

    performance_df["ttm_compset_unadjusted_revpar_local"] = (
        performance_df["ttm_compset_unadjusted_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )
    performance_df["ttm_compset_fully_adjusted_revpar_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )
    performance_df["ttm_compset_official_revpar_local"] = (
        performance_df["ttm_compset_official_revenue_local"]
        / performance_df["ttm_compset_bookable_days"]
    )

    performance_df["ttm_compset_unadjusted_adr_local"] = (
        performance_df["ttm_compset_unadjusted_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )
    performance_df["ttm_compset_fully_adjusted_adr_local"] = (
        performance_df["ttm_compset_fully_adjusted_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )
    performance_df["ttm_compset_official_adr_local"] = (
        performance_df["ttm_compset_official_revenue_local"]
        / performance_df["ttm_compset_booked_days"]
    )

    performance_df["ttm_compset_occupancy"] = (
        performance_df["ttm_compset_booked_days"] / performance_df["ttm_compset_bookable_days"]
    )

    return performance_df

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


@lru_cache()
def read_market_catalog() -> MarketCatalog:
    with open(MARKET_INFORMATION_JSON_FILE, "r") as ff:
        data = json.load(ff)
    catalog = MarketCatalog(**data)
    return catalog


@lru_cache()
def get_market_info_by_name(market_name: str) -> MarketInformation:
    catalog = read_market_catalog()
    for market in catalog.markets:
        if market.smith_travel_research_name == market_name:
            return market
    else:
        raise ValueError(f"No information for market '{market_name}'")


def _finalize_hotel_performance(performance_df) -> pd.DataFrame:
    performance_df = performance_df.reset_index(drop=False)
    performance_df = performance_df[OUTPUT_COLUMNS]
    return performance_df


def compute_hotel_performance(
    hotel_data: SmithTravelResearchCompsetData,
    all_seasonality_indices: Dict[str, Dict[int, Dict[int, float]]],
) -> pd.DataFrame:
    logger.info("Computing STR hotel performance")

    all_hotels = []
    for hotel in hotel_data.hotels():
        try:
            seasonality_index_by_month = select_seasonality_indices(
                all_seasonality_indices,
                city=hotel.city,
                bedroom_count=HOTEL_BEDROOM_COUNT,
            )
        except ValueError:
            # Skip units for which there are no seasonality indices
            logger.warning(
                "Skipping hotel (ID: %s)! No seasonality indices for city='%s'; bedroom count=%d",
                hotel.id,
                hotel.city,
                HOTEL_BEDROOM_COUNT,
            )
            continue
        ttm_compset_performance = _compute_hotel_ttm_performance(
            hotel, seasonality_indices=seasonality_index_by_month
        )

        all_hotels.append(ttm_compset_performance)
    ttm_performance = pd.concat(all_hotels).reset_index()
    finalized_ttm_performance = _finalize_hotel_performance(ttm_performance)
    return finalized_ttm_performance


def get_destination() -> S3Location:
    """Get the location of the destination file from S3 (i.e. the unit-level performance data)
    The destination is a CSV file of Sonder unit-level trailing twelve month performance.
    """
    dest = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.str_hotel_performance_results_s3_key,
    )
    return dest


@click.command()
@click.option(
    "--local-input-path",
    default=None,
    type=click.Path(readable=True, file_okay=False),
    help="Read Smith Travel Research hotel performance files from a local directory at the provided path. "
    "Note: Doing this will automatically set the `--no-s3` flag. (Default: read data from S3)",
)
@click.option(
    "--save-filename",
    default=None,
    type=click.Path(writable=True, dir_okay=False),
    help="Save resulting CSV file locally with the specified file name "
    "(Default: don't save locally)",
)
@click.option(
    "--no-s3",
    "upload_csv_to_s3",
    is_flag=True,
    default=True,
    help="Do not push the resulting CSV file to S3 (Default: push to S3)",
)
def main(local_input_path: Optional[Union[str, Path]], save_filename: str, upload_csv_to_s3: bool):
    if local_input_path is not None:
        local_input_path = Path(local_input_path)
        if upload_csv_to_s3:
            logger.warning("Disabling results upload to S3 because input file is local!")
        upload_csv_to_s3 = False

    seasonalities_query_results = seasonality.query_seasonality_indices()
    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    if local_input_path is None:
        data_store = SmithTravelResearchHotelDataStore()
        raw_hotel_performance = SmithTravelResearchCompsetData.from_data_store(data_store)
    else:
        raw_hotel_performance = SmithTravelResearchCompsetData.from_local_directory(
            local_input_path
        )

    hotel_performance = compute_hotel_performance(raw_hotel_performance, all_seasonality_indices)

    # Push prepared unit performance data to S3
    destination = get_destination()

    if save_filename is not None:
        logger.info("Writing output datafile locally: %s", save_filename)
        hotel_performance.to_csv(save_filename, index=False)

    if upload_csv_to_s3:
        logger.info(
            "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
        )
        utils.push_to_s3(hotel_performance, destination)
    else:
        logger.warning("Skipping writing results to S3!")


if __name__ == "__main__":
    main()
