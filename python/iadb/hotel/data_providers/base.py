import abc
import io
import pandas as pd
from dengbase.logger import logger
from pathlib import Path
from typing import Iterator, List, Union

from python.iadb.hotel.data_providers.data_store import HotelDataStore
from python.iadb.utils import Lodging, get_first_non_null_value


class HotelCompsetData(abc.ABC):
    file_names: List[str] = NotImplemented

    def __init__(self, compset_performance_data: pd.DataFrame, hotel_listing: pd.DataFrame):
        _compset_df = self._standardize_compset_performance_data(compset_performance_data)
        _hotel_listing_df = self._standardize_hotel_listing_data(hotel_listing)

        self._performance_df = _hotel_listing_df.merge(right=_compset_df, on="compset_id")

    @classmethod
    def from_data_store(cls, data_store: HotelDataStore) -> "HotelCompsetData":
        s3_keys = data_store.latest_s3_upload_keys(cls.file_names)
        logger.info(f"Reading hotel compset data from S3: {[str(loc) for loc in s3_keys]}")
        buffers = [data_store.read_from_s3(key) for key in s3_keys]
        return cls._from_files(buffers)

    @classmethod
    def from_local_directory(cls, path: Union[str, Path]) -> "HotelCompsetData":
        files = [Path(path) / filename for filename in cls.file_names]
        logger.info(f"Reading hotel compset data from local files: {files!r}")
        return cls._from_files(files)

    def hotels(self) -> Iterator[Lodging]:
        """Break out each hotel from a dataframe containing multiple hotels

        :return: An iterable consisting of each individual hotel
        """
        for (compset_id, hotel_id), hotel_df in self._performance_df.groupby(
            by=["compset_id", "hotel_id"]
        ):
            city = str(get_first_non_null_value(hotel_df, "city"))

            hotel = Lodging(id=str(hotel_id), city=city, performance=hotel_df)
            yield hotel

    @staticmethod
    @abc.abstractmethod
    def _standardize_hotel_listing_data(
        hotel_listing_data: pd.DataFrame,
    ) -> pd.DataFrame:
        pass

    @staticmethod
    @abc.abstractmethod
    def _standardize_compset_performance_data(
        compset_performance_data: pd.DataFrame,
    ) -> pd.DataFrame:
        pass

    @classmethod
    @abc.abstractmethod
    def _from_files(
        cls, files: Union[List[str], List[Path], List[io.BytesIO]]
    ) -> "HotelCompsetData":
        pass
