import datetime
import pandas as pd
import yaml
from collections import Counter
from dengbase.logger import logger
from functools import partial
from pathlib import Path
from typing import List, Optional, Union

from python.underwriting import queries
from python.underwriting.errors import DataCellCleaningError, DataValidationError, InvalidValueError
from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.overview_metric_configs import (
    OverviewMetricConfigurations,
)
from python.underwriting.underwriting_data_types.overview_metric_data_cleaning import (
    get_cleaner_function_for_field_type,
)
from python.underwriting.underwriting_data_types.registry import register

FIELD_TYPE_TO_CONVERTERS = {
    "integer": partial(pd.to_numeric, errors="coerce"),
    "float": partial(pd.to_numeric, errors="coerce"),
    "date": pd.to_datetime,
    "datetime": pd.to_datetime,
    "boolean": lambda series: series.astype("bool"),
    "text": lambda series: series.astype("object"),
    "url": lambda series: series.astype("object"),
}

OVERVIEW_METRIC_CONFIGURATIONS_YAML_PATH = Path(__file__).parent / "overview_metric_configs.yml"


@register("Overview Metrics")
class OverviewMetrics(BaseUnderwritingData):
    data_tab_name = "Export | Master Schema"
    description = "overview metrics"
    file_name_stem = "overview_metrics"
    snowflake_table_name = "UNDERWRITING_MODEL_OVERVIEW_METRICS"
    create_table_sql: str = queries.CREATE_OVERVIEW_METRICS_TABLE_SQL

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.configurations = self._read_configurations()

    @staticmethod
    def _read_configurations():
        with open(OVERVIEW_METRIC_CONFIGURATIONS_YAML_PATH, "r") as ff:
            contents = yaml.safe_load(ff)
        return OverviewMetricConfigurations(**contents["configurations"])

    def _clean_cells(self, cells: List[List[Cell]]) -> List[List[Cell]]:
        header_row = cells[0]
        category_header, field_header, data_header = header_row[:3]

        clean_cells = [[field_header, data_header]]

        for row in cells[1:]:
            category_cell, field_cell, data_cell = row[:3]

            field_name = self._clean_field_cell(field_cell)

            if not self.does_row_contain_valid_metric(category_cell, data_cell, field_name):
                continue

            try:
                self._clean_data_cell(data_cell, field_name)
            except InvalidValueError as exc:
                raise DataCellCleaningError(
                    f"Can't clean '{field_name}'!", field=field_name, value=data_cell.value
                ) from exc

            clean_cells.append([field_cell, data_cell])
        return clean_cells

    @staticmethod
    def _clean_field_cell(field_cell: Cell) -> str:
        # Ensure there is no leading/trailing whitespace in field names
        if not isinstance(field_cell.value, str):
            raise ValueError(f"Field names must be strings! Got {type(field_cell.value)}")

        field_name = field_cell.value.strip()
        field_cell.update(value=field_name)
        return field_name

    def does_row_contain_valid_metric(
        self, category_cell: Cell, data_cell: Cell, field_name: str
    ) -> bool:
        if not category_cell.value:
            return False

        data_cell.raise_for_error()

        if not self.configurations.is_field_expected(field_name):
            return False

        return True

    def _clean_data_cell(self, data_cell: Cell, field_name: str) -> None:
        field_type = self.configurations.get_field_type(field_name)
        field_configurations = self.configurations.get_field_configurations(field_name)
        null_values = self.configurations.get_null_values_for_field(field_name)

        value: Optional[Union[str, bool, int, float, datetime.datetime]]

        if (data_cell.value is None) or (data_cell.value == "") or (data_cell.value in null_values):
            value = None
        else:
            cleaner = get_cleaner_function_for_field_type(field_type.name)
            value = cleaner(data_cell, configurations=field_configurations)
        data_cell.update(value=value)

    def _standardize_data(self, data: pd.DataFrame) -> pd.DataFrame:
        converted_data = {}
        for overview_metric in data.itertuples(name="OverviewMetric"):
            fields = self.configurations.get_fields_by_name(overview_metric.Field)
            if not fields:
                logger.info(
                    f"Overview Metrics field '{overview_metric.Field}' "
                    f"is not included in YAML file. Skipping it..."
                )
                continue
            if not [field for field in fields if field.database_column_name]:
                logger.info(
                    f"Overview Metrics field '{overview_metric.Field}' "
                    f"has no target database column. Skipping it..."
                )
                continue
            for field in fields:
                converter = FIELD_TYPE_TO_CONVERTERS[field.type]
                series = pd.Series([overview_metric.Data])
                try:
                    converted_data[field.database_column_name] = converter(series)
                except Exception as exc:
                    raise DataCellCleaningError(
                        f"Can't standardize data for {field.type} field '{field.name}'!",
                        field=field.name,
                        value=overview_metric.Data,
                    ) from exc
        converted_df = pd.DataFrame(converted_data)
        return converted_df

    def _validate_cells(self, cells: List[List[Cell]]) -> None:
        column_name_mapping = self.configurations.get_database_column_name_mapping()

        counter = Counter(row[1].value for row in cells if row[1].value in column_name_mapping)
        duplicated_fields = [field for (field, count) in counter.most_common() if count > 1]
        if len(duplicated_fields) > 0:
            raise DataValidationError(
                f"Found {len(duplicated_fields)} fields with multiple entries in overview metrics: "
                f"{duplicated_fields}"
            )
