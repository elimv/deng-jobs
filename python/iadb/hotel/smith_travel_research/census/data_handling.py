from __future__ import annotations

import io
import os
import pandas as pd
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from typing import Iterable, List, Optional

from python.iadb.hotel.smith_travel_research.census.configurations import (
    Column,
    Configurations,
    ConvertibleColumnDataType,
)


class CensusManager:
    def __init__(
        self, bucket_name: str, discovery_prefix: str, done_prefix: str, output_prefix: str
    ):
        """An object to manage reading census files, writing formatted output files, and tracking
            which files have been processed.

        :param bucket_name: Name of the S3 bucket to use
        :param discovery_prefix: The location of raw census data files to read
        :param done_prefix: The location to put raw census data files that have been processed
        :param output_prefix: The location to write formatted census data
        """
        self.bucket_name = bucket_name
        self.discovery_prefix = discovery_prefix
        self.done_prefix = done_prefix
        self.output_prefix = output_prefix

        self._s3_hook = S3Hook()

    def discover_new_files(self) -> Iterable[str]:
        logger.info(
            f"Searching for new census file to load "
            f"(s3://{self.bucket_name}/{self.discovery_prefix})"
        )
        keys = self._s3_hook.list_keys(bucket_name=self.bucket_name, prefix=self.discovery_prefix)
        yield from keys

    def discover_extracted_files(self, tab_name) -> Iterable[str]:
        s3_key = f"{self.output_prefix}/{tab_name}"
        logger.info(f"Searching for extracted CSV data " f"(s3://{self.bucket_name}/{s3_key})")
        keys = self._s3_hook.list_keys(bucket_name=self.bucket_name, prefix=s3_key)
        yield from keys

    def read_from_s3(self, census_data: CensusData) -> None:
        buffer = io.BytesIO()
        s3_key = f"{self.discovery_prefix}/{census_data.file_name}"
        self._s3_hook.download_file(bucket_name=self.bucket_name, key=s3_key, download_file=buffer)
        census_data.load_data_from_buffer(buffer)

    def write_to_s3(self, census_data: CensusData) -> None:
        buffer = census_data.csv_to_buffer()
        s3_key = f"{self.output_prefix}/{census_data.tab_name}/{census_data.output_file_name}"
        self._s3_hook.load_file_obj(buffer, key=s3_key, bucket_name=self.bucket_name)

    def mark_file_as_done(self, file_name: str) -> None:
        source_s3_key = f"{self.discovery_prefix}/{file_name}"
        destination_s3_key = f"{self.done_prefix}/{file_name}"
        self._s3_hook.copy(
            source_bucket_name=self.bucket_name,
            dest_bucket_name=self.bucket_name,
            source_bucket_key=source_s3_key,
            dest_bucket_key=destination_s3_key,
        )
        self._s3_hook.delete_objects(bucket=self.bucket_name, keys=[source_s3_key])

    @classmethod
    def from_configurations(cls, bucket_name: str, configurations: Configurations):
        manager = CensusManager(
            bucket_name=bucket_name,
            discovery_prefix=(
                f"{configurations.s3.base_s3_prefix}/{configurations.s3.discovery_folder}"
            ),
            done_prefix=f"{configurations.s3.base_s3_prefix}/{configurations.s3.done_folder}",
            output_prefix=f"{configurations.s3.base_s3_prefix}/{configurations.s3.output_folder}",
        )
        return manager


class CensusData:
    def __init__(self, file_name: str, tab_name: str, columns: List[Column]):
        self.file_name = file_name
        self.tab_name = tab_name
        self.columns = columns
        self._data: Optional[pd.DataFrame] = None

    def load_data_from_buffer(self, buffer: io.BytesIO):
        column_datatypes = {col.name: col.data_type.dtype for col in self.columns}
        dataframe = pd.read_excel(
            buffer, sheet_name=self.tab_name, engine="openpyxl", dtype=column_datatypes
        )

        for col in self.columns:
            # Ensure all columns are present
            if col.name not in dataframe.columns:
                dataframe[col.name] = None
            # Set data type if additional conversion is required
            if isinstance(col.data_type, ConvertibleColumnDataType):
                dataframe[col.name] = col.data_type.convert_column(dataframe[col.name])

        # Drop extra columns
        column_names = [col.name for col in self.columns]
        columns_to_drop = set(dataframe.columns).difference(column_names)
        dataframe.drop(columns=columns_to_drop, inplace=True)

        # Reorder columns
        dataframe = dataframe[column_names]

        self._data = dataframe

    def format_data(self):
        extracted_data = self._data.copy(deep=True)

        # Rename columns
        name_mapping = {col.name: col.output_name for col in self.columns}
        extracted_data = extracted_data.rename(columns=name_mapping)

        extracted_data["status"] = self.tab_name
        extracted_data["report_date"] = self.report_date
        extracted_data["createdon"] = datetime.utcnow()
        self._data = extracted_data

    def csv_to_buffer(self) -> io.BytesIO:
        if self._data is None:
            raise RuntimeError("No data have been read! Read data before generating CSV")
        logger.info("Writing output buffer")
        csv_string = self._data.to_csv(index=False)
        buffer = io.BytesIO(csv_string.encode("utf-8"))
        buffer.seek(0)
        return buffer

    @property
    def base_file_name(self):
        return os.path.splitext(self.file_name)[0]

    @property
    def report_date(self) -> datetime:
        month, year = self.base_file_name.split("_")[-2:]
        report_date = datetime.strptime(f"{month}_{year}", "%B_%Y")
        return report_date

    @property
    def output_file_name(self) -> str:
        return f"{self.base_file_name}_{self.tab_name}.csv"
