import pandas as pd
from typing import List

from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import register


@register("Overview Metrics")
class OverviewMetrics(BaseUnderwritingData):
    data_tab_name = "Export | Master Schema"
    description = "overview metrics"
    file_name_stem = "overview_metrics"
    snowflake_table_name = "UNDERWRITING_MODEL_OVERVIEW_METRICS"

    @classmethod
    def _clean_cells(cls, cells: List[List[Cell]]) -> List[List[Cell]]:
        pass

    @staticmethod
    def _standardize_data(data: pd.DataFrame) -> pd.DataFrame:
        pass
