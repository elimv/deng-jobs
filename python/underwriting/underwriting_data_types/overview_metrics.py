import pandas as pd

from python.underwriting import queries
from python.underwriting.google_sheets import serial_number_format_to_datetime
from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData
from python.underwriting.underwriting_data_types.registry import register


@register("Overview Metrics")
class OverviewMetrics(BaseUnderwritingData):
    data_tab_name = "Export | Master Schema"
    description = "overview metrics"
    file_name_stem = "overview_metrics"
    snowflake_table_name = "UNDERWRITING_MODEL_OVERVIEW_METRICS"

    @staticmethod
    def _clean_google_sheets_dataframe(df: pd.DataFrame) -> pd.DataFrame:
        pass

    @staticmethod
    def _standardize_data(data: pd.DataFrame) -> pd.DataFrame:
        pass
