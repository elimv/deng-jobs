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
