import abc
import click
import enum
import io
import os
import pandas as pd
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from pathlib import Path
from pydantic.main import BaseModel
from typing import List, Optional, Union

from python.iadb.utils import load_configurations

BASE_S3_KEY_PREFIX = "investment_analyst_database/hotel_forecasting/smith_travel_research/census"
NEW_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/raw_data/new"
DONE_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/raw_data/done"
EXTRACTED_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/csv_extract"

CONFIGURATION_PATH = Path(__file__).parent / "extract_str_census_data_configurations.yaml"


class DataTypeEnum(enum.Enum):
    float = "float"
    str = "str"
    int = "int"

    @property
    def dtype(self):
        return self.value


class ConvertibleColumnDataType(BaseModel, abc.ABC):
    @abc.abstractmethod
    def convert_column(self, series: pd.Series) -> pd.Series:
        pass


class DatetimeType(ConvertibleColumnDataType):
    type = "datetime"
    format: str

    @property
    def dtype(self):
        return "str"

    def convert_column(self, series: pd.Series) -> pd.Series:
        converted = pd.to_datetime(series, format=self.format)
        return converted


class BoolType(ConvertibleColumnDataType):
    type = "bool"
    truthy: List[str]
    falsey: List[str]

    @property
    def dtype(self):
        return "str"

    @property
    def valid_values(self):
        return self.truthy + self.falsey

    def convert_column(self, series: pd.Series) -> pd.Series:
        if not series.isin(self.valid_values).all():
            raise ValueError(
                f"Invalid value found in column {series.name}. "
                f"Could not convert to boolean. "
                f"Valid values: True: {self.truthy!r}, False: {self.falsey!r}"
            )
        converted = series.isin(self.truthy)
        return converted


class DefaultIntType(ConvertibleColumnDataType):
    type = "default_int"
    default_value: int

    @property
    def dtype(self):
        return "str"

    def convert_column(self, series: pd.Series) -> pd.Series:
        converted = series.astype(float)
        converted.fillna(self.default_value, inplace=True)
        return converted.astype(int)


class Column(BaseModel):
    name: str
    output_name: str
    data_type: Union[DataTypeEnum, DatetimeType, BoolType, DefaultIntType] = DataTypeEnum.str


class Tab(BaseModel):
    name: str
    columns: List[Column]


class Configurations(BaseModel):
    tabs: List[Tab]


class CensusData:
    def __init__(self, file_name: str, tab_name: str, columns: List[Column]):
        self.file_name = file_name
        self.tab_name = tab_name
        self.columns = columns
        self._data: Optional[pd.DataFrame] = None

    def load_data_from_buffer(self, buffer: io.BytesIO):
        usecols = [col.name for col in self.columns]
        dtypes = {col.name: col.data_type.dtype for col in self.columns}
        dataframe = pd.read_excel(
            buffer, sheet_name=self.tab_name, engine="openpyxl", dtype=dtypes, usecols=usecols
        )

        for col in self.columns:
            if isinstance(col.data_type, ConvertibleColumnDataType):
                dataframe[col.name] = col.data_type.convert_column(dataframe[col.name])

        self._data = dataframe

    def format_data(self):
        extracted_data = self._data.copy(deep=True)

        # Rename columns
        name_mapping = {col.name: col.output_name for col in self.columns}
        extracted_data = extracted_data.rename(columns=name_mapping)

        extracted_data["status"] = self.tab_name
        extracted_data["report_date"] = datetime(year=2020, month=8, day=1)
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
        report_date = datetime.strptime(f"{month}_{year}", "%Y_%m")
        return report_date

    @property
    def output_file_name(self) -> str:
        return f"{self.base_file_name}_{self.tab_name}.csv"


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

    def read_from_s3(self, census_data: CensusData) -> None:
        buffer = io.BytesIO()
        s3_key = f"{self.discovery_prefix}/{census_data.file_name}"
        self._s3_hook.download_file(bucket_name=self.bucket_name, key=s3_key, download_file=buffer)
        census_data.load_data_from_buffer(buffer)

    def write_to_s3(self, census_data: CensusData) -> None:
        buffer = census_data.csv_to_buffer()
        s3_key = f"{self.output_prefix}/{census_data.output_file_name}"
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


@click.command()
def main():
    filename = "Pipeline_Existing_UnderRenovation_Database_US_August_2020.xlsx"

    configuration_dict = load_configurations(configuration_path=CONFIGURATION_PATH)
    configurations = Configurations(**configuration_dict)

    manager = CensusManager(
        bucket_name=os.environ["S3_BUCKET"],
        discovery_prefix=NEW_FILE_S3_KEY_PREFIX,
        done_prefix=DONE_FILE_S3_KEY_PREFIX,
        output_prefix=EXTRACTED_FILE_S3_KEY_PREFIX,
    )
    for tab in configurations.tabs:
        census_data = CensusData(file_name=filename, tab_name=tab.name, columns=tab.columns)
        manager.read_from_s3(census_data)
        census_data.format_data()
        manager.write_to_s3(census_data)
    manager.mark_file_as_done(filename)
