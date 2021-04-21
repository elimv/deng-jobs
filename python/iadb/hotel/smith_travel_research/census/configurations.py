"""Classes to represent configurations for processing Smith Travel Research hotel Census data."""

from pydantic.main import BaseModel
from typing import List, Union

from python.iadb.hotel.smith_travel_research.census.data_types import (
    BoolType,
    CategoricalType,
    DataTypeEnum,
    DatetimeType,
)


class Column(BaseModel):
    """Specification of a column to extract from a tab of a hotel Census data Excel file."""

    name: str
    output_name: str
    data_type: Union[DataTypeEnum, DatetimeType, BoolType, CategoricalType] = DataTypeEnum.str


class Tab(BaseModel):
    """Configurations specifying the data in a single tab of a hotel Census data Excel file."""

    name: str
    census_group: str
    columns: List[Column]


class S3DataConfigurations(BaseModel):
    """Configurations specifying hotel Census data location/destination in S3."""

    base_s3_prefix: str
    discovery_folder: str
    done_folder: str
    output_folder: str


class Configurations(BaseModel):
    """Configurations for hotel Census data extraction, formatting, and loading processes."""

    s3: S3DataConfigurations
    tabs: List[Tab]
