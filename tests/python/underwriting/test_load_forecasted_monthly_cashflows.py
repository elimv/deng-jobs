import json
import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner
from typing import Any, Dict, List, Tuple

from python.underwriting.forecasted_monthly_cashflows import (
    load_forecasted_monthly_cashflows as load_cashflows,
)

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def mock_google_sheets(mocker):
    responses: Dict[Tuple[str, str], pd.DataFrame] = {}

    def register(*, spreadsheet_url: str, worksheet_tab_name: str, data: List[List[Any]]):
        responses[(spreadsheet_url, worksheet_tab_name)] = data

    class MockedGoogleSheets:
        def read_sheet_as_dataframe(self, spreadsheet_url: str, worksheet_tab_name: str):
            table = responses[(spreadsheet_url, worksheet_tab_name)]
            columns = table[0]
            data = table[1:]
            return pd.DataFrame(data=data, columns=columns)

    mocker.patch.object(load_cashflows, "GoogleSheets", MockedGoogleSheets)

    return register


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data():
    cashflows_json = (
        RESOURCES_DIRECTORY / "raw_monthly_cashflows_by_floorplan_from_google_sheets.json"
    )
    with open(cashflows_json, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def prepared_monthly_cashflow_by_floorplan():
    cashflows_csv = RESOURCES_DIRECTORY / "monthly_cashflows_by_floorplan.csv"
    data = pd.read_csv(cashflows_csv, comment="#", parse_dates=["Date"])
    return data


@pytest.fixture
def pipedrive_deals():
    pipedrive_deals_csv = RESOURCES_DIRECTORY / "pipedrive_deals.csv"
    df = pd.read_csv(pipedrive_deals_csv)
    return df


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mocker,
    freezer,
    pipedrive_deals,
    raw_monthly_cashflows_by_floorplan_data,
    prepared_monthly_cashflow_by_floorplan,
    test_bucket_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=load_cashflows.UNDERWRITING_DEALS_SQL, dataframe=pipedrive_deals
    )

    mock_google_sheets(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=load_cashflows.CASHFLOW_EXPORT_TAB,
        data=raw_monthly_cashflows_by_floorplan_data,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(load_cashflows.main, catch_exceptions=False)

    assert result.exit_code == 0

    # Check S3 bucket
    csv_file_s3_key = (
        "underwriting_models/results/deal-id_10885/"
        f"monthly_cashflows_by_floorplan_10885_{timestamp}.csv"
    )
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=csv_file_s3_key,
    )
    retrieved_df = pd.read_csv(retrieved_data["Body"], comment="#", parse_dates=["Date"])
    pd.testing.assert_frame_equal(retrieved_df, prepared_monthly_cashflow_by_floorplan)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert load_cashflows.CREATE_TABLE_SQL == first_query_executed

    # Verify S3 files were loaded to snowflake
    args, kwargs = mock_load_csv_from_s3.call_args
    assert kwargs["s3_bucket"] == test_bucket_name
    assert kwargs["s3_key"] == csv_file_s3_key
