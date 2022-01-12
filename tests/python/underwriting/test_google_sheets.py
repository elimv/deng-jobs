import pygsheets
import pytest
import re

from python.underwriting import google_sheets
from python.underwriting.google_sheets import CellContainsAnError


def test_cell_raises_CellContainsAnError_when_it_contains_an_error_with_a_message():
    cell_error_message = "Unresolved sheet name 'Calcs | Burn Days'."
    cell_data = {
        "effectiveValue": {"errorValue": {"message": cell_error_message, "type": "REF"}},
        "formattedValue": "#REF!",
        "userEnteredValue": {
            "errorValue": f"{{'type': 'REF', 'message': \"{cell_error_message}\"}}"
        },
    }
    pygsheets_cell = pygsheets.Cell("A1", cell_data=cell_data)

    cell = google_sheets.Cell.from_pygsheets_cell(pygsheets_cell)

    with pytest.raises(
        CellContainsAnError,
        match=re.escape(f'Cell contains REF error: "{cell_error_message}"'),
    ):
        cell.raise_for_error()


def test_cell_raises_CellContainsAnError_when_it_contains_an_error_without_a_message():
    cell_data = {
        "effectiveValue": {"errorValue": {"type": "REF"}},
        "formattedValue": "#REF!",
        "userEnteredValue": {"errorValue": "{'type': 'REF'}"},
    }
    pygsheets_cell = pygsheets.Cell("A1", cell_data=cell_data)

    cell = google_sheets.Cell.from_pygsheets_cell(pygsheets_cell)

    with pytest.raises(CellContainsAnError, match=re.escape("Cell contains REF error: None")):
        cell.raise_for_error()


def test_get_spreadsheet_id_from_url_returns_id_when_url_is_correctly_formatted():
    spreadsheet_id = "this-is-the-spreadsheet-id"
    correctly_formatted_spreadsheet_url = (
        f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit#gid=0"
    )

    extracted_spreadsheet_id = google_sheets.get_spreadsheet_id_from_url(
        correctly_formatted_spreadsheet_url
    )
    assert extracted_spreadsheet_id == spreadsheet_id


@pytest.mark.parametrize(
    "bad_spreadsheet_url",
    [
        "https://other.com/this/is/an/incorrect/url.html",
        "https://docs.google.com/this/is/not/a/spreadsheet",
    ],
)
def test_get_spreadsheet_id_from_url_raises_exception_when_url_does_not_match_format(
    bad_spreadsheet_url,
):
    with pytest.raises(google_sheets.GoogleSheetsError):
        google_sheets.get_spreadsheet_id_from_url(bad_spreadsheet_url)
