import botocore.exceptions
import datetime
import json
import pandas as pd
import pathlib
import pytest
import re
from click.testing import CliRunner
from typing import Any, Dict, List, Tuple

import python.underwriting.queries as underwriting_queries
from python.underwriting import google_sheets
from python.underwriting import load_data_from_underwriting_sheets as load_cashflows
from python.underwriting.google_sheets import GoogleSheetsData
from python.underwriting.underwriting_data_types.monthly_cashflows import (
    SQUARE_METRES_TO_SQUARE_FEET,
    MonthlyCashflows,
)

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def mock_google_sheets(mocker, monkeypatch):
    monkeypatch.setenv("UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT", "credentials JSON string")
    responses: Dict[Tuple[str, str], Tuple[pd.DataFrame, datetime.datetime]] = {}

    def register(
        *,
        spreadsheet_url: str,
        worksheet_tab_name: str,
        data: List[List[Any]],
        last_updated_datetime: datetime.datetime,
    ):
        responses[(spreadsheet_url, worksheet_tab_name)] = (data, last_updated_datetime)

    def mocked_read_sheet_as_dataframe(self, spreadsheet_url: str, worksheet_tab_name: str):
        table, last_updated_datetime = responses[(spreadsheet_url, worksheet_tab_name)]
        columns = table[0]
        data = table[1:]
        df = pd.DataFrame(data=data, columns=columns)
        return GoogleSheetsData(dataframe=df, last_updated_datetime_utc=last_updated_datetime)

    mocker.patch.object(
        google_sheets.GoogleSheets, "read_sheet_as_dataframe", mocked_read_sheet_as_dataframe
    )
    mocker.patch.object(google_sheets.GoogleSheets, "__init__", return_value=None)

    google_sheets_reader = google_sheets.GoogleSheets(
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT"
    )
    google_sheets_reader.register = register
    return google_sheets_reader


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data():
    cashflows_json = (
        RESOURCES_DIRECTORY / "raw_monthly_cashflows_by_floorplan_from_google_sheets.json"
    )
    with open(cashflows_json, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_quantity_zero(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data
    quantity_index = data[0].index("Quantity")
    for row in data[1:]:
        if row[0] == 2:  # Floorplan 2
            row[quantity_index] = 0
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_blank_stabilized_revpar(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data
    quantity_index = data[0].index("Stabilized 2019 RevPAR (static)")
    for row in data[1:]:
        if row[0] == 2:  # Floorplan 2
            row[quantity_index] = ""
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_errors(raw_monthly_cashflows_by_floorplan_data):
    data = raw_monthly_cashflows_by_floorplan_data
    checkout_index = data[0].index("Total Checkouts")
    for index, row in enumerate(data[1:]):
        if row[0] == 2:  # FLoorplan 2
            row[checkout_index] = f"#N/A index: {index}"
    return data


@pytest.fixture
def prepared_monthly_cashflow_by_floorplan():
    cashflows_csv = RESOURCES_DIRECTORY / "monthly_cashflows_by_floorplan.csv"
    data = pd.read_csv(
        cashflows_csv,
        comment="#",
        parse_dates=["Date", "extracted_datetime", "last_updated_datetime"],
    )
    return data


@pytest.fixture
def deals_with_no_previous_extraction():
    deals_csv = RESOURCES_DIRECTORY / "deals.csv"
    df = pd.read_csv(deals_csv)
    df["MOST_RECENT_SHEET_EXTRACTION_DATETIME"] = None
    df["MOST_RECENT_SHEET_UPDATED_DATETIME"] = None
    return df


@pytest.fixture
def previous_extracted_sheet_updated_datetime():
    dt = datetime.datetime(2021, 4, 21, 17, 35, 00)
    return dt


@pytest.fixture
def deals_with_previous_extraction(
    deals_with_no_previous_extraction, previous_extracted_sheet_updated_datetime
):
    deals = deals_with_no_previous_extraction

    extracted_datetime = previous_extracted_sheet_updated_datetime + datetime.timedelta(days=1)

    deals["MOST_RECENT_SHEET_EXTRACTION_DATETIME"] = extracted_datetime
    deals["MOST_RECENT_SHEET_UPDATED_DATETIME"] = previous_extracted_sheet_updated_datetime
    return deals


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mocker,
    freezer,
    deals_with_no_previous_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_monthly_cashflows_by_floorplan_data,
    prepared_monthly_cashflow_by_floorplan,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_extraction,
        params=(
            f"{test_iadb_database_name}.IA_FORECASTING.FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN",
        ),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(load_cashflows.main, ["--underwriting-data", "Monthly Cashflows"])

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
    retrieved_df = pd.read_csv(
        retrieved_data["Body"],
        comment="#",
        parse_dates=["Date", "extracted_datetime", "last_updated_datetime"],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_monthly_cashflow_by_floorplan)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL == first_query_executed

    # Verify S3 files were loaded to snowflake
    args, kwargs = mock_load_csv_from_s3.call_args
    assert kwargs["s3_bucket"] == test_bucket_name
    assert kwargs["s3_key"] == csv_file_s3_key


def test_end_to_end_with_outdated_previous_extraction(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mocker,
    freezer,
    deals_with_previous_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_monthly_cashflows_by_floorplan_data,
    prepared_monthly_cashflow_by_floorplan,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_previous_extraction,
        params=(
            f"{test_iadb_database_name}.IA_FORECASTING.FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN",
        ),
    )

    extracted_sheet_updated_datetime = (
        previous_extracted_sheet_updated_datetime + datetime.timedelta(days=1)
    )
    prepared_monthly_cashflow_by_floorplan[
        "last_updated_datetime"
    ] = extracted_sheet_updated_datetime

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(load_cashflows.main, ["--underwriting-data", "Monthly Cashflows"])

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
    retrieved_df = pd.read_csv(
        retrieved_data["Body"],
        comment="#",
        parse_dates=["Date", "extracted_datetime", "last_updated_datetime"],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_monthly_cashflow_by_floorplan)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL == first_query_executed

    # Verify S3 files were loaded to snowflake
    args, kwargs = mock_load_csv_from_s3.call_args
    assert kwargs["s3_bucket"] == test_bucket_name
    assert kwargs["s3_key"] == csv_file_s3_key


def test_end_to_end_with_up_to_date_previous_extraction(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mocker,
    freezer,
    deals_with_previous_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_monthly_cashflows_by_floorplan_data,
    prepared_monthly_cashflow_by_floorplan,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_previous_extraction,
        params=(
            f"{test_iadb_database_name}.IA_FORECASTING.FORECASTED_MONTHLY_CASHFLOWS_BY_FLOORPLAN",
        ),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(load_cashflows.main, ["--underwriting-data", "Monthly Cashflows"])

    assert result.exit_code == 0

    # Check that no new files added to S3 bucket
    csv_file_s3_key = (
        "underwriting_models/results/deal-id_10885/"
        f"monthly_cashflows_by_floorplan_10885_{timestamp}.csv"
    )
    with pytest.raises(
        botocore.exceptions.ClientError,
        match=re.escape(
            "An error occurred (NoSuchKey) when calling the GetObject operation: "
            "The specified key does not exist"
        ),
    ):
        s3_connection.get_object(
            Bucket=test_bucket_name,
            Key=csv_file_s3_key,
        )

    # Verify S3 files were not loaded to snowflake
    mock_load_csv_from_s3.assert_not_called()


def test_monthly_cashflows_tolerates_missing_sqft_data(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"
    cashflow_data = raw_monthly_cashflows_by_floorplan_data

    area_index = cashflow_data[0].index("Sqft")
    for record in cashflow_data[1:]:
        record[area_index] = ""

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert df["Sqft"].isnull().all()


def test_monthly_cashflows_tolerates_missing_sqm_data(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"
    cashflow_data = raw_monthly_cashflows_by_floorplan_data

    area_index = cashflow_data[0].index("Sqft")
    cashflow_data[0][area_index] = "Sqm"
    for record in cashflow_data[1:]:
        record[area_index] = ""

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert "Sqft" in df.columns
    assert "Sqm" not in df.columns
    assert df["Sqft"].isnull().all()


def test_monthly_cashflows_converts_sqm_to_sqft(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"
    cashflow_data = raw_monthly_cashflows_by_floorplan_data

    area_index = cashflow_data[0].index("Sqft")
    cashflow_data[0][area_index] = "Sqm"
    for record in cashflow_data[1:]:
        record[area_index] = 1.0

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert all(df["Sqft"] == SQUARE_METRES_TO_SQUARE_FEET)


def test_monthly_cashflows_ignores_row_with_quantity_zero(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data_with_quantity_zero,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data_with_quantity_zero,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert all(df["Quantity"] > 0)


def test_monthly_cashflows_ignores_row_with_blank_stabilized_revpar(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data_with_blank_stabilized_revpar,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data_with_blank_stabilized_revpar,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert all(df["Stabilized 2019 RevPAR (static)"] > 0)


def test_monthly_cashflows_converts_errors_to_na(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data_with_errors,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data_with_errors,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert not any(df["Total Checkouts"].astype("str").str.startswith("#N/A"))
