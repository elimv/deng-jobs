import datetime
import pandas as pd
import pytest
import typing
from typing import Any, Callable, Dict, List
from unittest.mock import MagicMock

from python.underwriting.errors import DataValidationError
from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types import OverviewMetrics
from python.underwriting.underwriting_data_types.overview_metric_configs import (
    Field,
    FieldType,
    OverviewMetricConfigurations,
)
from tests.python.underwriting.utils import read_cells_from_data


class Mapping(typing.NamedTuple):
    field_name: str
    database_column_name: str


def _generate_overview_metrics_cells(
    overview_metrics_sheet_data: Dict[str, str],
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


def _generate_overview_metric_configurations(
    overview_metrics_mappings: List[Mapping],
) -> OverviewMetricConfigurations:
    fields = [
        Field(
            name=mapping.field_name, type="text", database_column_name=mapping.database_column_name
        )
        for mapping in overview_metrics_mappings
    ]
    overview_metrics_configurations = OverviewMetricConfigurations(
        field_types=[FieldType(name="text")], fields=fields
    )
    return overview_metrics_configurations


@pytest.fixture
def overview_metrics_creator(
    mocker,
) -> Callable[[List[Mapping], Dict[str, str]], OverviewMetrics]:
    def creator(
        overview_metrics_mappings: List[Mapping], overview_metrics_sheet_data: Dict[str, str]
    ) -> OverviewMetrics:
        deal_id = 100
        sheet_url = "url"
        update_datetime = datetime.datetime(2022, 3, 16, 12, 9, 45)

        google_sheets_reader = MagicMock()
        google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
            _generate_overview_metrics_cells(overview_metrics_sheet_data)
        )
        overview_metrics_configurations = _generate_overview_metric_configurations(
            overview_metrics_mappings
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
    overview_metrics_mappings = [
        Mapping("field A", "database column X"),
        Mapping("field B", "database column Y"),
    ]
    overview_metrics_sheet_data = {"field A": "value for field A", "field B": "value for field B"}

    expected_values = {
        "database column X": "value for field A",
        "database column Y": "value for field B",
    }

    overview_metrics = overview_metrics_creator(
        overview_metrics_mappings, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)


@pytest.mark.parametrize(
    "overview_metrics_sheet_data,expected_values",
    [
        ({"field A": "value for field A"}, {"database column X": "value for field A"}),
        ({"field B": "value for field B"}, {"database column X": "value for field B"}),
    ],
)
def test_overview_metrics_supports_alternative_field_names_with_same_destination_in_configurations(
    overview_metrics_creator, overview_metrics_sheet_data, expected_values
):
    overview_metrics_mapping = [
        Mapping("field A", "database column X"),
        Mapping("field B", "database column X"),
    ]

    overview_metrics = overview_metrics_creator(
        overview_metrics_mapping, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)


def test_overview_metrics_supports_writing_field_to_multiple_destinations(overview_metrics_creator):
    overview_metrics_mapping = [
        Mapping("field A", "database column X"),
        Mapping("field A", "database column Y"),
    ]
    overview_metrics_sheet_data = {"field A": "value for field A", "field B": "value for field B"}

    expected_values = {
        "database column X": "value for field A",
        "database column Y": "value for field A",
    }

    overview_metrics = overview_metrics_creator(
        overview_metrics_mapping, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)


def test_overview_metrics_ignores_fields_in_sheet_without_destination_configured(
    overview_metrics_creator,
):
    overview_metrics_mapping = [Mapping("field A", "database column X")]
    overview_metrics_sheet_data = {"field A": "value for field A", "field B": "value for field B"}

    expected_values = {"database column X": "value for field A"}

    overview_metrics = overview_metrics_creator(
        overview_metrics_mapping, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)


def test_overview_metrics_only_loads_fields_that_have_a_matching_configuration(
    overview_metrics_creator,
):
    overview_metrics_mappings = [
        Mapping("field A", "database column X"),
        Mapping("field B", "database column Y"),
    ]
    overview_metrics_sheet_data = {"field A": "value for field A"}

    expected_values = {"database column X": "value for field A"}

    overview_metrics = overview_metrics_creator(
        overview_metrics_mappings, overview_metrics_sheet_data
    )
    _assert_extracted_values_are_as_expected(expected_values, overview_metrics)


def test_overview_metrics_raises_if_multiple_provided_fields_have_same_destination_configured(
    overview_metrics_creator,
):
    overview_metrics_mappings = [
        Mapping("field A", "database column X"),
        Mapping("field B", "database column X"),
    ]
    overview_metrics_sheet_data = {"field A": "value for field A", "field B": "value for field B"}

    with pytest.raises(DataValidationError):
        _ = overview_metrics_creator(overview_metrics_mappings, overview_metrics_sheet_data)
