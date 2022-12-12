import datetime
import pathlib
import pytest
from unittest.mock import MagicMock

from python.underwriting.errors import DataValidationError
from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types import OverviewMetrics
from tests.python.underwriting.utils import read_cells_from_gzip

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def overview_metrics_data():
    overview_metrics_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets.json.gz"
    )
    return read_cells_from_gzip(overview_metrics_json_gzipped)


@pytest.fixture
def overview_metrics_data_with_duplicated_field():
    overview_metrics_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets_with_duplicate.json.gz"
    )
    return read_cells_from_gzip(overview_metrics_json_gzipped)


def test_creating_overview_metrics_from_google_sheet_raises_error_if_duplicated_field(
    overview_metrics_data_with_duplicated_field,
):
    deal_id = 100
    sheet_url = "url"
    update_datetime = datetime.datetime(2022, 3, 16, 12, 9, 45)

    google_sheets_reader = MagicMock()
    google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
        overview_metrics_data_with_duplicated_field
    )

    with pytest.raises(DataValidationError):
        OverviewMetrics.from_google_sheet(
            deal_id=deal_id,
            url=sheet_url,
            google_sheets_reader=google_sheets_reader,
            last_updated_datetime=update_datetime,
        )


@pytest.mark.parametrize(
    "row_data", [("some-category", "unrecognized-field", "the-value"), ("", "", "")]
)
def test_creating_overview_metrics_from_google_sheet_allows_unrecognized_fields_to_be_duplicated(
    overview_metrics_data, row_data
):
    category, field, value = row_data
    unrecognized_field = [
        Cell(value=category, formatted_value=category, link=None, error=None),
        Cell(value=field, formatted_value=field, link=None, error=None),
        Cell(value=value, formatted_value=value, link=None, error=None),
    ]
    overview_metrics_data.extend([unrecognized_field, unrecognized_field])

    deal_id = 100
    sheet_url = "url"
    update_datetime = datetime.datetime(2022, 3, 16, 12, 9, 45)

    google_sheets_reader = MagicMock()
    google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
        overview_metrics_data
    )

    overview_metrics = OverviewMetrics.from_google_sheet(
        deal_id=deal_id,
        url=sheet_url,
        google_sheets_reader=google_sheets_reader,
        last_updated_datetime=update_datetime,
    )
    assert isinstance(overview_metrics, OverviewMetrics)


def test_creating_overview_metrics_cleans_integer_according_to_configurations(
    overview_metrics_data,
):
    field_names = [row[1].value for row in overview_metrics_data]
    index = field_names.index("Reviewer 1 Final Score")
    overview_metrics_data[index][2].update("❌")

    deal_id = 100
    sheet_url = "url"
    update_datetime = datetime.datetime(2022, 3, 16, 12, 9, 45)

    google_sheets_reader = MagicMock()
    google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
        overview_metrics_data
    )

    overview_metrics = OverviewMetrics.from_google_sheet(
        deal_id=deal_id,
        url=sheet_url,
        google_sheets_reader=google_sheets_reader,
        last_updated_datetime=update_datetime,
    )
    extracted_values = overview_metrics.to_dataframe().to_dict()
    review_score_series_values = extracted_values["reviewer1_final_brand_review_score"]
    assert review_score_series_values[0] == 0.0
