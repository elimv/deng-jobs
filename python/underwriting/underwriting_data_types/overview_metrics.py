import datetime
import pandas as pd
import pydantic
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Union

from python.underwriting import queries
from python.underwriting.errors import InvalidValueError
from python.underwriting.google_sheets import Cell, serial_number_format_to_datetime
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import register


class FieldType(pydantic.BaseModel):
    name: str
    null_values: List[str] = []


class Field(pydantic.BaseModel):
    name: str
    type: str
    database_column_name: Optional[str]
    null_values: List[str] = []


class OverviewMetricConfigurations(pydantic.BaseModel):
    field_types: List[FieldType]
    fields: List[Field]

    def get_database_column_name_mapping(self) -> Dict[str, str]:
        return {
            field.name: field.database_column_name
            for field in self.fields
            if field.database_column_name is not None
        }

    def is_field_expected(self, field_name: str) -> bool:
        return field_name in self._get_fields()

    def get_field_type(self, field_name: str) -> FieldType:
        field = self._get_field_by_name(field_name)
        return self._get_field_type_by_name(field.type)

    def _get_field_by_name(self, field_name: str) -> Field:
        fields = self._get_fields()
        return fields[field_name]

    def _get_fields(self) -> Dict[str, Field]:
        fields = {field.name: field for field in self.fields}
        return fields

    def get_null_values_for_field(self, field_name: str) -> List[str]:
        field = self._get_field_by_name(field_name)
        field_type = self.get_field_type(field_name)

        null_values = ["NULL"] + field.null_values + field_type.null_values
        return null_values

    def _get_field_type_by_name(self, type_name: str) -> FieldType:
        types = self._get_field_types()
        return types[type_name]

    def _get_field_types(self) -> Dict[str, FieldType]:
        field_types = {field_type.name: field_type for field_type in self.field_types}
        return field_types


@register("Overview Metrics")
class OverviewMetrics(BaseUnderwritingData):
    data_tab_name = "Export | Master Schema"
    description = "overview metrics"
    file_name_stem = "overview_metrics"
    snowflake_table_name = "UNDERWRITING_MODEL_OVERVIEW_METRICS"
    create_table_sql: str = queries.CREATE_OVERVIEW_METRICS_TABLE_SQL

    def __init__(self, *args, **kwargs):
        with open(Path(__file__).parent / "overview_metric_configs.yml", "r") as ff:
            contents = yaml.safe_load(ff)
        self.configurations = OverviewMetricConfigurations(**contents["configurations"])
        super().__init__(*args, **kwargs)

    def _clean_cells(self, cells: List[List[Cell]]) -> List[List[Cell]]:
        header_row = cells[0]
        category_header, field_header, data_header = header_row[:3]

        clean_cells = [[field_header, data_header]]

        for row in cells[1:]:
            category, field, data = row[:3]
            if not category.value:
                continue

            if not isinstance(field.value, str):
                raise ValueError(f"Field names must be strings! Got {type(field.value)}")

            data.raise_for_error()

            field_name = field.value.strip()
            if not self.configurations.is_field_expected(field_name):
                continue

            # Ensure there is no leading/trailing whitespace in field names
            field.update(value=field_name)

            field_type = self.configurations.get_field_type(field_name)

            null_values = self.configurations.get_null_values_for_field(field_name)

            value: Optional[Union[str, bool, int, float, datetime.datetime]]
            if (data.value is None) or (data.value == "") or (data.value in null_values):
                value = None
            elif field_type.name == "integer":
                if not isinstance(data.value, int):
                    raise InvalidValueError(
                        f"Can't clean '{field_name}'! Expected integer, got {type(data.value)}",
                        field=field_name,
                        value=data.value,
                    )
                value = int(data.value)
            elif field_type.name == "float":
                if not isinstance(data.value, (float, int)):
                    raise InvalidValueError(
                        f"Can't clean '{field_name}'! Expected float, got {type(data.value)}",
                        field=field_name,
                        value=data.value,
                    )
                value = float(data.value)
            elif field_type.name == "boolean":
                if isinstance(data.value, bool):
                    value = data.value
                elif isinstance(data.value, str):
                    if data.value.lower() not in ["yes", "✅", "❌", "no"]:
                        raise InvalidValueError(
                            f"Can't clean '{field_name}'! "
                            f"Value cannot be converted to boolean ('{data.value}')! "
                            f"Value (in lower case) must be in ['yes', '✅', '❌', 'no'].",
                            field=field_name,
                            value=data.value,
                        )
                    value = data.value.lower() in ["yes", "✅"]
                else:
                    raise InvalidValueError(
                        f"Can't clean '{field_name}'! "
                        f"Unexpected data type for boolean field: {type(data.value)}! "
                        f"Expected `bool` or `str`",
                        field=field_name,
                        value=data.value,
                    )
            elif field_type.name in ["date", "datetime"]:
                if not isinstance(data.value, (float, int)):
                    raise InvalidValueError(
                        f"Can't clean '{field_name}'! "
                        f"Can only convert floats or ints to datetimes, got {type(data.value)}",
                        field=field_name,
                        value=data.value,
                    )
                value = serial_number_format_to_datetime(float(data.value))
            elif field_type.name == "text":
                value = data.value
            elif field_type.name == "url":
                value = data.link or data.value
            else:
                raise InvalidValueError(
                    f"Can't clean '{field_name}'! Unrecognized data type: '{field_type.name}!",
                    field=field_name,
                    value=data.value,
                )

            data.update(value=value)

            clean_cells.append([field, data])
        return clean_cells

    def _standardize_data(self, data: pd.DataFrame) -> pd.DataFrame:
        transposed_df = data.set_index("Field").transpose()

        column_name_mapping = self.configurations.get_database_column_name_mapping()

        export_columns_df = self._drop_field_without_database_column_name(
            column_name_mapping, transposed_df
        )
        standardized_df = export_columns_df.rename(columns=column_name_mapping)

        return standardized_df

    @staticmethod
    def _drop_field_without_database_column_name(column_name_mapping, transposed_df):
        column_names = set(transposed_df.columns)
        columns_to_drop = column_names.difference(column_name_mapping.keys())
        export_columns_df = transposed_df.drop(columns=columns_to_drop)
        return export_columns_df
