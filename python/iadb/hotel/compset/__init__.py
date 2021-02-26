from enum import Enum
from pathlib import Path
from typing import Union

from python.iadb.hotel.compset.base import HotelCompsetData
from python.iadb.hotel.compset.smith_travel_research import SmithTravelResearchCompsetData
from python.iadb.hotel.data_store import HotelDataStore


class HotelDataProvider(Enum):
    SMITH_TRAVEL_RESEARCH = "Smith Travel Research"
    KALIBRI = "kalibri"


_HOTEL_DATA_PROVIDERS = {HotelDataProvider.SMITH_TRAVEL_RESEARCH: SmithTravelResearchCompsetData}


def construct_compset_data(
    *, provider: HotelDataProvider, data_source: Union[str, Path, HotelDataStore]
) -> HotelCompsetData:
    hotel_compset_data_class = _HOTEL_DATA_PROVIDERS[provider]
    if isinstance(data_source, HotelDataStore):
        compset_data = hotel_compset_data_class.from_data_store(data_source)
    else:
        compset_data = hotel_compset_data_class.from_local_directory(data_source)
    return compset_data
