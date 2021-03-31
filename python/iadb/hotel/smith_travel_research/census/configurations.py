import abc
import enum
import pandas as pd
from pydantic.main import BaseModel
from typing import List, Union

DTYPES = {"identifier": "int", "number": "float", "str": "str"}


class DataTypeEnum(enum.Enum):
    number = "number"
    str = "str"
    identifier = "identifier"

    @property
    def dtype(self):
        return DTYPES[self.value]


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


class Tab(BaseModel):
    name: str
    census_group: str
    columns: List[Column]


class S3DataConfigurations(BaseModel):
    base_s3_prefix: str
    discovery_folder: str
    done_folder: str
    output_folder: str


class Configurations(BaseModel):
    s3: S3DataConfigurations
    tabs: List[Tab]
