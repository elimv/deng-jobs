import datetime
import pandas as pd
import pytest
from typing import Any, Callable, Dict, List
from unittest.mock import MagicMock

from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types import OverviewMetrics
from python.underwriting.underwriting_data_types.overview_metric_configs import (
    Field,
    FieldType,
    OverviewMetricConfigurations,
)
from tests.python.underwriting.utils import read_cells_from_data


def _generate_overview_metrics_cells(
    overview_metrics_sheet_data: Dict[str, str]
) -> List[List[Cell]]:
    data = [_generate_overview_metric_header()]
    for field_name, field_value in overview_metrics_sheet_data.items():
        data.append(_generate_overview_metrics_row(field_name, field_value))
    return read_cells_from_data(data)


def _generate_overview_metric_header() -> List[Dict[str, Any]]:
    row = [
        _generate_data_for_google_spreadsheet_string_valued_cell("Category"),
        _generate_data_for_google_spreadsheet_string_valued_cell("Field"),
        _generate_data_for_google_spreadsheet_string_valued_cell("Data"),
    ]
    return row


def _generate_data_for_google_spreadsheet_string_valued_cell(value: str) -> Dict[str, Any]:
    cell_data = {
        "effectiveValue": {"stringValue": value},
        "formattedValue": value,
        "userEnteredValue": {"stringValue": value},
    }
    return cell_data


def _generate_overview_metrics_row(field_name: str, field_value: str) -> List[Dict[str, Any]]:
    row = [
        _generate_data_for_google_spreadsheet_string_valued_cell("Test Field"),
        _generate_data_for_google_spreadsheet_string_valued_cell(field_name),
        _generate_data_for_google_spreadsheet_string_valued_cell(field_value),
    ]
    return row


def _generate_overview_metric_configurations(overview_metrics_mapping):
    fields = [
        Field(name=field_name, type="text", database_column_name=column_name)
        for field_name, column_name in overview_metrics_mapping.items()
    ]
    overview_metrics_configurations = OverviewMetricConfigurations(
        field_types=[FieldType(name="text")], fields=fields
    )
    return overview_metrics_configurations


@pytest.fixture
def overview_metrics_creator(mocker) -> Callable[[Dict[str, str], Dict[str, str]], OverviewMetrics]:
    def creator(overview_metrics_mapping, overview_metrics_sheet_data) -> OverviewMetrics:
        deal_id = 100
        sheet_url = "url"
        update_datetime = datetime.datetime(2022, 3, 16, 12, 9, 45)

        google_sheets_reader = MagicMock()
        google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
            _generate_overview_metrics_cells(overview_metrics_sheet_data)
        )
        overview_metrics_configurations = _generate_overview_metric_configurations(
            overview_metrics_mapping
        )
        mocker.patch.object(
            OverviewMetrics, "_read_configurations", return_value=overview_metrics_configurations
        )
        overview_metrics = OverviewMetrics.from_google_sheet(
            deal_id=deal_id,
            url=sheet_url,
            google_sheets_reader=google_sheets_reader,
            last_updated_datetime=update_datetime,
        )
        return overview_metrics

    return creator


def _assert_extracted_values_are_as_expected(
    expected_values: Dict[str, Any], overview_metrics: OverviewMetrics
):
    expected_values["deal_id"] = overview_metrics.deal_id
    expected_values["extracted_datetime"] = pd.Timestamp(overview_metrics.extracted_datetime)
    expected_values["last_updated_datetime"] = pd.Timestamp(overview_metrics.last_updated_datetime)
    expected_values["link_to_underwriting"] = overview_metrics.spreadsheet_url

    extracted_values = overview_metrics.to_dataframe().to_dict()

    expected_extracted_data = {key: {0: value} for key, value in expected_values.items()}

    assert extracted_values == expected_extracted_data


def test_overview_metrics_are_mapped_according_to_configurations(overview_metrics_creator):
    overview_metrics_mapping = {"A": "X", "B": "Y"}
    overview_metrics_sheet_data = {"A": "value for A", "B": "value for B"}

    expected_values = {"X": "value for A", "Y": "value for B"}

    overview_metrics = overview_metrics_creator(
        overview_metrics_mapping, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)
