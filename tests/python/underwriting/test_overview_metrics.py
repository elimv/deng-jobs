import gzip
import json
import pathlib
import pytest
from unittest.mock import MagicMock

from python.underwriting.errors import DataValidationError
from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types import OverviewMetrics

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def overview_metrics_data_with_duplicated_field():
    overview_metrics_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets_with_duplicate.json.gz"
    )
    with gzip.open(overview_metrics_json_gzipped, "r") as ff:
        data = json.load(ff)

    cells = []
    for raw_row in data:
        cell_row = []
        for cell_data in raw_row:
            cell = Cell(
                value=list(cell_data["effectiveValue"].values())[0],
                formatted_value=cell_data["formattedValue"],
                link=None,
                error=None,
            )
            cell_row.append(cell)
        cells.append(cell_row)

    return cells


def test_creating_overview_metrics_from_google_sheet_raises_error_if_duplicated_field(
    overview_metrics_data_with_duplicated_field,
):
    deal_id = 100
    sheet_url = "url"

    google_sheets_reader = MagicMock()
    google_sheets_reader.read_all_cells_from_spreadsheet_worksheet.return_value = (
        overview_metrics_data_with_duplicated_field
    )

    with pytest.raises(DataValidationError):
        OverviewMetrics.from_google_sheet(
            deal_id=deal_id, url=sheet_url, google_sheets_reader=google_sheets_reader
        )
