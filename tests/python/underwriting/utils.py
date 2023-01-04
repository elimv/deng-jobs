import gzip
import json
import pathlib
from typing import Any, Dict, List

from python.underwriting.google_sheets import Cell


def read_cells_from_gzip(path: pathlib.Path) -> List[List[Cell]]:
    with gzip.open(path, "r") as ff:
        data = json.load(ff)

    cells = read_cells_from_data(data)

    return cells


def read_cells_from_data(data: List[List[Dict[str, Any]]]) -> List[List[Cell]]:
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
