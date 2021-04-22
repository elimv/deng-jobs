"""Objects to work with Smith Travel Research hotel Census data."""

from __future__ import annotations

import io
import os
import pandas as pd
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from typing import Iterator, Optional

from python.iadb.hotel.smith_travel_research.census.configurations import Configurations, Tab
from python.iadb.hotel.smith_travel_research.census.data_types import ConvertibleColumnDataType


class CensusManager:
    """An object to help manage Smith Travel Research Census data files.

    This object is responsible for reading census files, writing formatted output files,
    and tracking which files have been processed.
    """

    def __init__(
        self, bucket_name: str, discovery_prefix: str, done_prefix: str, output_prefix: str
    ):
        """Construct an object to manage Smith Travel Research census data files.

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

    def discover_new_files(self) -> Iterator[str]:
        """Return an iterator over not-yet-extracted census data files."""
        logger.info(
            f"Searching for new census file to load "
            f"(s3://{self.bucket_name}/{self.discovery_prefix})"
        )
        keys = self._s3_hook.list_keys(bucket_name=self.bucket_name, prefix=self.discovery_prefix)
        yield from keys

    def discover_extracted_files(self, census_group: str) -> Iterator[str]:
        """Return an iterator over extracted files for hotels in a particular state.

        :param census_group: Hotel state for which to find extracted files.
        :return: An iterator over data files for hotels in the requested state.
        """
        s3_key = f"{self.output_prefix}/{census_group}"
        logger.info(f"Searching for extracted CSV data " f"(s3://{self.bucket_name}/{s3_key})")
        keys = self._s3_hook.list_keys(bucket_name=self.bucket_name, prefix=s3_key)
        yield from keys

    def read_from_s3(self, census_data: CensusData) -> None:
        """Read census data from file on S3.

        The file to read is specified with as CensusData object. The data that are read
        are loaded into the same CensusData object.

        :param census_data: A CensusData object representing the data to read. The data are
            loaded into this object.
        """
        buffer = io.BytesIO()
        s3_key = f"{self.discovery_prefix}/{census_data.file_name}"
        self._s3_hook.download_file(bucket_name=self.bucket_name, key=s3_key, download_file=buffer)
        census_data.load_data_from_buffer(buffer)

    def write_to_s3(self, census_data: CensusData) -> None:
        """Write extracted census data in CSV format to the appropriate place in S3.

        :param census_data: A CensusData object representing extracted data to write
        """
        buffer = census_data.csv_to_buffer()
        s3_key = f"{self.output_prefix}/{census_data.census_group}/{census_data.output_file_name}"
        self._s3_hook.load_file_obj(buffer, key=s3_key, bucket_name=self.bucket_name)

    def mark_file_as_done(self, file_name: str) -> None:
        """Mark a Census data file as done.

        Files that are done are indicated by having their S3 key start with the `done_prefix`.
        In practice this is done by copying the file in S3 and deleting the original file (i.e.
        S3 key starts with `discovery_prefix`).

        :param file_name: Name of the file to mark as done.
        """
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
        """Create a CensusManager object from a bucket name and a Configurations object.

        Note: The bucket name is not included in configurations because it is meant
            to be set based on the environment in which the script runs, and not a
            hardcoded configuration set in a YAML file.

        :param bucket_name: The name of the S3 bucket that will be used
        :param configurations: An instance of Configurations that defines the S3 key prefixes
        :return: An instance of CensusManager
        """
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
    """Representation of a table of Smith Travel Research Census data.

    The data represent a single tab from a single Excel (.xlsx) Census file.
    The data are not loaded from the Excel file until explicitly done by calling
    the `load_data_from_buffer` method.
    """

    def __init__(self, file_name: str, tab: Tab):
        """Construct a CensusData object.

        :param file_name: The name of the Excel (.xlsx) file the data represents.
        :param tab: The Tab object representing the tab in the Excel spreadsheet.
        """
        self.file_name = file_name
        self._tab = tab
        self._raw_data: Optional[pd.DataFrame] = None
        self._formatted_data: Optional[pd.DataFrame] = None

    def load_data_from_buffer(self, buffer: io.BytesIO):
        """Load Excel (.xlsx) data from a BytesIO buffer.

        This method sets the data in place - it returns nothing.
        """
        column_datatypes = {col.name: col.data_type.dtype for col in self._tab.columns}
        dataframe = pd.read_excel(
            buffer, sheet_name=self._tab.name, engine="openpyxl", dtype=column_datatypes
        )

        self._raw_data = dataframe

    def format_data(self) -> None:
        """Format the data according to the column definitions.

        The following steps are performed:
          - Unwanted columns are dropped,
          - Columns are reordered,
          - Data are converted the appropriate type, and
          - Columns are renamed and additional metadata columns are added.

        This method updates the data in place - it returns nothing.
        """
        if self._raw_data is None:
            raise RuntimeError(
                "No data are present! Read data with `load_data_from_buffer` before formatting it"
            )

        formatted_data = self._raw_data.copy(deep=True)
        formatted_data = self._add_missing_columns(formatted_data)
        formatted_data = self._convert_column_data_types(formatted_data)
        formatted_data = self._drop_unnecessary_columns(formatted_data)
        formatted_data = self._reorder_columns(formatted_data)
        formatted_data = self._rename_columns(formatted_data)
        formatted_data = self._add_metadata_columns(formatted_data)

        self._formatted_data = formatted_data

    def _add_missing_columns(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        for col in self._tab.columns:
            # Ensure all columns are present
            if col.name not in formatted_data.columns:
                formatted_data[col.name] = None
        return formatted_data

    def _convert_column_data_types(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        for col in self._tab.columns:
            # Set data type if additional conversion is required
            if isinstance(col.data_type, ConvertibleColumnDataType):
                formatted_data[col.name] = col.data_type.convert_column(formatted_data[col.name])
        return formatted_data

    def _drop_unnecessary_columns(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        column_names = [col.name for col in self._tab.columns]
        columns_to_drop = set(formatted_data.columns).difference(column_names)
        formatted_data.drop(columns=columns_to_drop, inplace=True)
        return formatted_data

    def _reorder_columns(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        column_names = [col.name for col in self._tab.columns]
        formatted_data = formatted_data[column_names]
        return formatted_data

    def _rename_columns(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        name_mapping = {col.name: col.output_name for col in self._tab.columns}
        formatted_data = formatted_data.rename(columns=name_mapping)
        return formatted_data

    def _add_metadata_columns(self, formatted_data: pd.DataFrame) -> pd.DataFrame:
        formatted_data["census_group"] = self._tab.census_group
        formatted_data["report_date"] = self.report_date
        formatted_data["createdon"] = datetime.utcnow()
        return formatted_data

    def csv_to_buffer(self) -> io.BytesIO:
        """Format the data to CSV and write it to a BytesIO buffer.

        The CSV string is encoded in UTF-8 before writing to the buffer.
        The BytesIO buffer is rewound so it is ready to be read.

        :return: A BytesIO buffer of UTF-8 encoded CSV data
        """
        if self._formatted_data is None:
            raise RuntimeError(
                "No formatted data are present! Read data with `load_data_from_buffer` and "
                "format it with `format_data` before generating CSV"
            )
        logger.info("Writing output buffer")
        csv_string = self._formatted_data.to_csv(index=False)
        buffer = io.BytesIO(csv_string.encode("utf-8"))
        buffer.seek(0)
        return buffer

    @property
    def base_file_name(self):
        """Input file's base name (i.e. without the extension).

        :return: The file name without the extension
        """
        return os.path.splitext(self.file_name)[0]

    @property
    def report_date(self) -> datetime:
        """Parse the data file name to determine the date of the report.

        The date is expected to be in "%B_%Y" format (e.g. August_2020)
        just before the file extension. The date should be preceded by
        an underscore.

        :return: A datetime object representing the report's date
        """
        month, year = self.base_file_name.split("_")[-2:]
        report_date = datetime.strptime(f"{month}_{year}", "%B_%Y")
        return report_date

    @property
    def output_file_name(self) -> str:
        """Name of the CSV file of formatted data extracted from the input file.

        :return: A file name
        """
        return f"{self.base_file_name}_{self.census_group}.csv"

    @property
    def census_group(self) -> str:
        """State of the hotels represented in the group of Census data."""
        return self._tab.census_group
