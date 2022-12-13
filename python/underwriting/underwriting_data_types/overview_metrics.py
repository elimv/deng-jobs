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
    Field,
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
        header_row = [
            Cell(value="field"),
            Cell(value="database_column_name"),
            Cell(value="value"),
            Cell(value="type"),
        ]

        clean_cells = [header_row]
        non_header_rows = cells[1:]
        for row in non_header_rows:
            category_cell, field_cell, data_cell = row[:3]

            self._clean_field_cell(field_cell)

            if self._should_row_be_skipped(category_cell, field_cell, data_cell):
                continue

            fields = self.configurations.get_fields_by_name(field_cell.value)
            for field in fields:
                try:
                    clean_cell = self._clean_data_cell_for_a_specific_field(data_cell, field)
                except InvalidValueError as exc:
                    raise DataCellCleaningError(
                        f"Can't clean '{field.name}' "
                        f"for database destination '{field.database_column_name}'!",
                        field=field.name,
                        value=data_cell.value,
                    ) from exc

                clean_row = [
                    field_cell,
                    Cell(value=field.database_column_name),
                    clean_cell,
                    Cell(value=field.type),
                ]

                clean_cells.append(clean_row)
            self._validate_database_columns_are_not_used_multiple_times(clean_cells)
        return clean_cells

    @staticmethod
    def _clean_field_cell(field_cell: Cell) -> None:
        # Ensure there is no leading/trailing whitespace in field names
        if not isinstance(field_cell.value, str):
            raise ValueError(f"Field names must be strings! Got {type(field_cell.value)}")

        field_name = field_cell.value.strip()
        field_cell.update(value=field_name)

    def _should_row_be_skipped(
        self, category_cell: Cell, field_cell: Cell, data_cell: Cell
    ) -> bool:
        if not self.does_row_contain_valid_metric(category_cell, data_cell, field_cell):
            return True

        fields = self.configurations.get_fields_by_name(field_cell.value)
        if not fields:
            logger.info(
                f"Overview Metrics field '{field_cell.value}' "
                f"is not included in YAML file. Skipping it..."
            )
            return True
        if not [field for field in fields if field.database_column_name]:
            logger.info(
                f"Overview Metrics field '{field_cell.value}' "
                f"has no target database column. Skipping it..."
            )
            return True
        return False

    def does_row_contain_valid_metric(
        self, category_cell: Cell, data_cell: Cell, field_cell: Cell
    ) -> bool:
        if not category_cell.value:
            return False

        data_cell.raise_for_error()

        if not self.configurations.is_field_expected(field_cell.value):
            return False

        return True

    def _clean_data_cell_for_a_specific_field(self, data_cell: Cell, field: Field) -> Cell:
        value: Optional[Union[str, bool, int, float, datetime.datetime]]

        if (
            (data_cell.value is None)
            or (data_cell.value == "")
            or (data_cell.value in self.configurations.get_null_values_for_field(field))
        ):
            value = None
        else:
            cleaner = get_cleaner_function_for_field_type(field.type)
            value = cleaner(data_cell, configurations=field.configurations)
        clean_cell = Cell(value=value, error=data_cell.error, link=data_cell.link)
        return clean_cell

    @staticmethod
    def _validate_database_columns_are_not_used_multiple_times(cells: List[List[Cell]]) -> None:
        database_column_cells = (row[1] for row in cells)
        counter = Counter(cell.value for cell in database_column_cells)
        reused_database_column_names = [
            database_column_name
            for (database_column_name, count) in counter.most_common()
            if count > 1
        ]
        if len(reused_database_column_names) > 0:
            raise DataValidationError(
                f"Found {len(reused_database_column_names)} database columns that "
                f"are used multiple times: {reused_database_column_names}"
            )

    def _standardize_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Convert data types, and discard unnecessary metadata (field name, and field type)

        :param data: A pandas dataframe containing overview metrics data
            that need to be standardized. Columns should be:
            - field: the field name of the entry in the Google sheet
            - database_column_name: the name of the database column in which to insert the value
            - value: the value
            - type: the name of the FieldType. This is used to convert the value to the appropriate
                pandas data type

        :return: A pandas dataframe consisting of one row of values. The column names are the
            name of the database columns in which to insert the values
        """
        converted_data = {}
        for overview_metric in data.itertuples(name="OverviewMetric"):
            converter = FIELD_TYPE_TO_CONVERTERS[overview_metric.type]
            series = pd.Series([overview_metric.value])
            try:
                converted_data[overview_metric.database_column_name] = converter(series)
            except Exception as exc:
                raise DataCellCleaningError(
                    f"Can't standardize data for {overview_metric.type} "
                    f"field '{overview_metric.field}' / "
                    f"database column '{overview_metric.database_column_name}!",
                    field=overview_metric.field,
                    value=overview_metric.value,
                ) from exc
        converted_df = pd.DataFrame(converted_data)
        return converted_df

    def _validate_cells(self, cells: List[List[Cell]]) -> None:
        counter = Counter(
            row[1].value for row in cells if row[1].value in self.configurations.field_names
        )
        duplicated_fields = [field for (field, count) in counter.most_common() if count > 1]
        if len(duplicated_fields) > 0:
            raise DataValidationError(
                f"Found {len(duplicated_fields)} fields with multiple entries in overview metrics: "
                f"{duplicated_fields}"
            )
