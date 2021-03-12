from enum import Enum
from pathlib import Path
from typing import Union

from python.iadb.constants import Constants
from python.iadb.hotel.data_providers.base import HotelCompsetData
from python.iadb.hotel.data_providers.data_store import HotelDataStore
from python.iadb.hotel.data_providers.kalibri import KalibriCompsetData
from python.iadb.hotel.data_providers.smith_travel_research import SmithTravelResearchCompsetData


class HotelDataProvider(Enum):
    SMITH_TRAVEL_RESEARCH = "Smith Travel Research"
    KALIBRI = "kalibri"


_HOTEL_DATA_PROVIDERS = {
    HotelDataProvider.SMITH_TRAVEL_RESEARCH: SmithTravelResearchCompsetData,
    HotelDataProvider.KALIBRI: KalibriCompsetData,
}
_BASE_S3_KEY_FOR_DATA_PROVIDER = {
    HotelDataProvider.SMITH_TRAVEL_RESEARCH: Constants.str_hotel_performance_base_s3_key,
    HotelDataProvider.KALIBRI: Constants.kalibri_hotel_performance_base_s3_key,
}


def construct_compset_data(
    *, provider: HotelDataProvider, data_source: Union[str, Path, HotelDataStore]
) -> HotelCompsetData:
    hotel_compset_data_class = _HOTEL_DATA_PROVIDERS[provider]
    if isinstance(data_source, HotelDataStore):
        compset_data = hotel_compset_data_class.from_data_store(data_source)
    else:
        compset_data = hotel_compset_data_class.from_local_directory(data_source)
    return compset_data


def construct_data_store(*, provider: HotelDataProvider):
    base_s3_key = _BASE_S3_KEY_FOR_DATA_PROVIDER[provider]
    hotel_data_store = HotelDataStore(base_s3_key=base_s3_key)
    return hotel_data_store
