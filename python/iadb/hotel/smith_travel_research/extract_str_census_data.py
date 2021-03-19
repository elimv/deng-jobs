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
from typing import List, Union

from python.iadb import utils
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


class Column(BaseModel):
    name: str
    output_name: str
    data_type: Union[DataTypeEnum, DatetimeType, BoolType] = DataTypeEnum.str


class Configurations(BaseModel):
    columns: List[Column]


def mark_file_as_done(filename: str) -> None:
    s3_hook = S3Hook()
    source_s3_key = f"{NEW_FILE_S3_KEY_PREFIX}/{filename}"
    destination_s3_key = f"{DONE_FILE_S3_KEY_PREFIX}/{filename}"
    bucket = os.environ["S3_BUCKET"]
    s3_hook.copy(
        source_bucket_name=bucket,
        dest_bucket_name=bucket,
        source_bucket_key=source_s3_key,
        dest_bucket_key=destination_s3_key,
    )
    s3_hook.delete_objects(bucket=bucket, keys=[source_s3_key])


@click.command()
def main():
    filename = "Pipeline_Existing_UnderRenovation_Database_US_August_2020.xlsx"

    configuration_dict = load_configurations(configuration_path=CONFIGURATION_PATH)
    configurations = Configurations(**configuration_dict)

    census_data = read_census_data(filename, columns=configurations.columns)
    extracted_data = format_census_data(census_data, columns=configurations.columns)

    upload_results_to_s3(extracted_data)
    mark_file_as_done(filename)


def read_census_data(filename, columns: List[Column]):
    s3_hook = S3Hook()
    buffer = io.BytesIO()
    s3_key = f"{NEW_FILE_S3_KEY_PREFIX}/{filename}"
    s3_hook.download_file(bucket_name=os.environ["S3_BUCKET"], key=s3_key, download_file=buffer)

    usecols = [col.name for col in columns]
    dtypes = {col.name: col.data_type.dtype for col in columns}
    census_data = pd.read_excel(
        buffer, sheet_name="Existing", engine="openpyxl", dtype=dtypes, usecols=usecols
    )

    for col in columns:
        if isinstance(col.data_type, ConvertibleColumnDataType):
            census_data[col.name] = col.data_type.convert_column(census_data[col.name])

    return census_data


def format_census_data(census_data, columns: List[Column]):
    extracted_data = census_data.copy(deep=True)

    # Rename columns
    name_mapping = {col.name: col.output_name for col in columns}
    extracted_data = extracted_data.rename(columns=name_mapping)

    extracted_data["status"] = "Existing"
    extracted_data["report_date"] = datetime(year=2020, month=8, day=1)
    extracted_data["createdon"] = datetime.utcnow()
    return extracted_data


def upload_results_to_s3(extracted_data):
    # Push prepared unit performance data to S3
    destination = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=f"{EXTRACTED_FILE_S3_KEY_PREFIX}/"
        f"Pipeline_Existing_UnderRenovation_Database_US_August_2020.csv",
    )
    logger.info(
        "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
    )
    utils.push_to_s3(extracted_data, destination)
