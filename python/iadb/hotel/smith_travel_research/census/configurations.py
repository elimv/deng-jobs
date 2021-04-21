"""Classes to represent configurations for processing Smith Travel Research hotel Census data."""

import abc
import enum
import pandas as pd
from pydantic.main import BaseModel
from typing import Dict, List, Union

DTYPES = {"identifier": "int", "number": "float", "str": "str"}


class DataTypeEnum(enum.Enum):
    """Value values for basic data types.

    These data types don't require additional conversion.
    If flexible configuration, default values, or complex conversion is required
    a subclass of ConvertibleColumnDatatype can be used.
    """

    number = "number"
    str = "str"
    identifier = "identifier"

    @property
    def dtype(self):
        """Pandas dtype to use when reading a file.

        :return: Pandas-appropriate dtype string.
        """
        return DTYPES[self.value]


class ConvertibleColumnDataType(BaseModel, abc.ABC):
    """A base class for flexible data conversion classes."""

    @abc.abstractmethod
    def convert_column(self, series: pd.Series) -> pd.Series:
        """Abstract method to convert pandas Series to appropriate values."""
        pass


class DatetimeType(ConvertibleColumnDataType):
    """Data type to convert strings to datetime objects."""

    type = "datetime"
    format: str

    @property
    def dtype(self):
        """Raw data type to use when reading a file.

        :return: Pandas-appropriate dtype string.
        """
        return "str"

    def convert_column(self, series: pd.Series) -> pd.Series:
        """Convert column data to datetime values.

        :param series: A pandas Series of strings to be converted to datetimes.
        :return: A pandas Sereis of datetime objects.
        """
        converted = pd.to_datetime(series, format=self.format)
        return converted


class BoolType(ConvertibleColumnDataType):
    """Data type to convert strings to boolean values."""

    type = "bool"
    truthy: List[str]
    falsey: List[str]

    @property
    def dtype(self):
        """Raw data type to use when reading a file.

        :return: Pandas-appropriate dtype string.
        """
        return "str"

    @property
    def valid_values(self):
        """All valid values for the data."""
        return self.truthy + self.falsey

    def convert_column(self, series: pd.Series) -> pd.Series:
        """Convert column data to boolean values.

        :param series: A pandas Series of strings to be converted to boolean values.
        :return: A pandas Series of boolean values.
        """
        if not series.isin(self.valid_values).all():
            raise ValueError(
                f"Invalid value found in column {series.name}. "
                f"Could not convert to boolean. "
                f"Valid values: True: {self.truthy!r}, False: {self.falsey!r}"
            )
        converted = series.isin(self.truthy)
        return converted


class CategoricalType(ConvertibleColumnDataType):
    """Data type to convert categorical strings to a normalized value."""

    type = "categorical"
    categories: Dict[str, List[str]]

    @property
    def dtype(self):
        """Raw data type to use when reading a file.

        :return: Pandas-appropriate dtype string.
        """
        return "str"

    @property
    def mapping(self) -> Dict[str, str]:
        mapping = {}
        for category, aliases in self.categories.items():
            mapping[category] = category
            for alias in aliases:
                mapping[alias] = category
        return mapping

    @property
    def valid_values(self) -> List[str]:
        """All valid values for the data."""
        return list(self.mapping.keys())

    def convert_column(self, series: pd.Series) -> pd.Series:
        """Convert column data to boolean values.

        :param series: A pandas Series of strings to be converted to boolean values.
        :return: A pandas Series of boolean values.
        """
        if not series.isin(self.valid_values).all():
            invalid_values = pd.unique(series[~series.isin(self.valid_values)])
            raise ValueError(
                f"Invalid values found in column '{series.name}': {invalid_values}. "
                f"Could not normalize the categorical value. "
                f"Valid values: {self.valid_values}"
            )
        converted = series.replace(self.mapping)
        return converted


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
