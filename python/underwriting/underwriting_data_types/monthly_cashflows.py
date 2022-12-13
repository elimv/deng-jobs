import copy
import pandas as pd
from typing import Any, Dict, List

from python.underwriting import queries
from python.underwriting.google_sheets import (
    Cell,
    CellContainsAnError,
    serial_number_format_to_datetime,
)
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import register

SQUARE_METRES_TO_SQUARE_FEET = 10.7639
GOOGLE_SHEET_COLUMN_DTYPES = {
    "Bedroom Count": "int",
    "Sleep Count": "int",
    "Quantity": "int",
    "Quantity Live": "int",
    "Date": "float",
    "Stabilized 2019 RevPAR (static)": "float",
    "Scenario RevPAR Index (Baseline = 100%)": "float",
    "Seasonalized Occupancy": "float",
    "Seasonalized ADR": "float",
    "Booked Days": "float",
    "Total Checkouts": "float",
}

COLUMN_NAME_MAPPING = {
    "deal_id": "deal_id",
    "Floorplan": "floorplan",
    "Bedroom Count": "bedroom_count",
    "Kitchen  Type": "kitchen_type",
    "Sleep Count": "sleep_count",
    "Quantity Live": "total_units",
    "Quantity": "total_units",
    "Sqft": "surface_area_sqft",
    "Sqm": "surface_area_sqm",
    "Month #": "month_number",
    "Date": "month_start_date",
    "Stabilized 2019 RevPAR (static)": "building_stabilized_2019_revpar_static",
    "COVID Seasonalized Recovery RevPAR Index": "covid_seasonalized_recovery_revpar_index",
    "Scenario RevPAR Index (Baseline = 100%)": "scenario_revpar_index",
    "Inflation Index": "inflation_index",
    "Inflation Index [RevPAR]": "inflation_index",
    "Ramp RevPAR Index": "ramp_revpar_index",
    "Seasonalized RevPAR": "building_seasonalized_revpar",
    "Seasonalized Occupancy": "seasonalized_occupancy",
    "Seasonalized ADR": "seasonalized_adr",
    "Bookable Days": "bookable_days",
    "Length of Stay": "length_of_stay",
    "Booked Days": "booked_days",
    "Total Checkouts": "total_checkouts",
    "Revenue": "revenue",
    "Currency Symbol": "currency_symbol",
    "Currency Code": "currency_code",
    "extracted_datetime": "extracted_datetime",
    "last_updated_datetime": "last_updated_datetime",
    "link_to_underwriting": "link_to_underwriting",
}


@register("Monthly Cashflows")
class MonthlyCashflows(BaseUnderwritingData):
    data_tab_name = "Export | Monthly Cash Flows By Floor Plan"
    description = "monthly cashflows by floorplan"
    file_name_stem = "monthly_cashflows_by_floorplan"
    snowflake_table_name = "FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN"
    create_table_sql = queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL

    def _validate_cells(self, cells: List[List[Cell]]) -> None:
        pass

    @classmethod
    def _clean_cells(cls, cells: List[List[Cell]]) -> List[List[Cell]]:
        clean_cells = copy.deepcopy(cells)
        header_row = clean_cells[0]
        cls._clean_column_names_in_header(header_row)
        cls._drop_bad_rows(clean_cells)
        cls._convert_date_column_to_datetime(clean_cells)
        cls._strip_values_with_errors(clean_cells)
        return clean_cells

    @staticmethod
    def _clean_column_names_in_header(header_row: List[Cell]) -> None:
        for cell in header_row:
            if not isinstance(cell.value, str):
                raise ValueError("Cell values in the header row must be strings!")
            value = cell.value.strip().replace("\n", " ")
            column_name = COLUMN_NAME_MAPPING.get(value, value)
            cell.update(value=column_name)

    @classmethod
    def _drop_bad_rows(cls, cells: List[List[Cell]]) -> None:
        column_names = [
            cell.value for cell in cells[0] if isinstance(cell.value, str) and cell.value
        ]

        to_remove = []
        for index, row in enumerate(cells[1:], 1):
            row_values = [cell.value for cell in row]
            row_values_by_name = dict(zip(column_names, row_values))
            if cls._is_bad_row(row_values_by_name):
                to_remove.append(index)

        for index in reversed(sorted(to_remove)):
            cells.pop(index)

    @staticmethod
    def _is_bad_row(row_values_by_name: Dict[str, Any]) -> bool:
        is_bad = (
            (row_values_by_name["month_start_date"] == "NULL")
            or (row_values_by_name["building_stabilized_2019_revpar_static"] == "")
            or (row_values_by_name["total_units"] == 0)
            or (row_values_by_name["month_start_date"] is None)
        )
        return is_bad

    @staticmethod
    def _convert_date_column_to_datetime(cells: List[List[Cell]]) -> None:
        column_names = [cell.value for cell in cells[0]]
        date_index = column_names.index("month_start_date")

        for row in cells[1:]:
            cell = row[date_index]
            if not isinstance(cell.value, (int, float)):
                raise ValueError(
                    "Date column (`month_start_date`) value must be numerical (int or float) "
                    "to be converted to datetime!"
                )
            datetime = serial_number_format_to_datetime(cell.value)
            cell.update(value=datetime)

    @staticmethod
    def _strip_values_with_errors(cells: List[List[Cell]]) -> None:
        number_of_columns = len([cell.value for cell in cells[0]])

        for row in cells[1:]:
            for cell in row[:number_of_columns]:
                try:
                    cell.raise_for_error()
                except CellContainsAnError:
                    cell.update(value=None)

    def _standardize_data(self, data: pd.DataFrame) -> pd.DataFrame:
        conversion = 1.0
        if "surface_area_sqm" in data.columns:
            conversion = SQUARE_METRES_TO_SQUARE_FEET

        data = data.rename(columns={"surface_area_sqm": "surface_area_sqft"})

        try:
            data["surface_area_sqft"] = data["surface_area_sqft"].astype("float") * conversion
        except ValueError:
            data["surface_area_sqft"] = None

        return data
