import abc
import enum
import pandas as pd
from pydantic.main import BaseModel
from typing import List, Union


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
