import botocore.exceptions
import datetime
import gzip
import json
import pandas as pd
import pathlib
import pytest
import re
from click.testing import CliRunner
from typing import Any, Dict, List, Union

import python.underwriting.queries as underwriting_queries
from python.underwriting import load_data_from_underwriting_sheets as load_underwriting_data
from python.underwriting.underwriting_data_types.monthly_cashflows import (
    SQUARE_METRES_TO_SQUARE_FEET,
    MonthlyCashflows,
)

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture(params=["Quantity Live", "Quantity"])
def raw_monthly_cashflows_by_floorplan_data(request):
    cashflows_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_monthly_cashflows_by_floorplan_from_google_sheets.json.gz"
    )
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)

    # Find the cell in the header row with the value "Quantity Live"
    # and replace the value with either "Quantity Live" (no change) or "Quantity".
    # This will ensure we test our code with both possibiy header naming schemes.
    quantity_index = _get_cell_index(data[0], key="Quantity Live")
    _set_cell_value(data[0][quantity_index], request.param)
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_quantity_zero(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data

    # The column with number of units may be called either "Quantity Live" or "Quantity"
    try:
        quantity_index = _get_cell_index(data[0], key="Quantity Live")
    except ValueError:
        quantity_index = _get_cell_index(data[0], key="Quantity")

    floorplan_index = _get_cell_index(data[0], key="Floorplan")
    for row in data[1:]:
        floorplan_cell = row[floorplan_index]
        if floorplan_cell["effectiveValue"]["numberValue"] == 2:  # Floorplan 2
            quantity_cell = row[quantity_index]
            _set_cell_value(quantity_cell, value=0)
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_blank_stabilized_revpar(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data
    static_revpar_index = _get_cell_index(data[0], "Stabilized 2019 RevPAR (static)")
    floorplan_index = _get_cell_index(data[0], key="Floorplan")
    for row in data[1:]:
        floorplan_cell = row[floorplan_index]
        if floorplan_cell["effectiveValue"]["numberValue"] == 2:  # Floorplan 2
            cell = row[static_revpar_index]
            _set_cell_value(cell, value="")
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_dates_with_errors(raw_monthly_cashflows_by_floorplan_data):
    data = raw_monthly_cashflows_by_floorplan_data
    date_index = _get_cell_index(data[0], "Date")
    floorplan_index = _get_cell_index(data[0], key="Floorplan")
    for index, row in enumerate(data[1:]):
        floorplan_cell = row[floorplan_index]
        if floorplan_cell["effectiveValue"]["numberValue"] == 2:  # Floorplan 2
            cell = row[date_index]
            error = {"type": "N/A", "message": f"index: {index}"}
            _set_cell_value(cell, value=error)
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_checkouts_with_errors(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data
    checkouts_index = _get_cell_index(data[0], "Total Checkouts")
    floorplan_index = _get_cell_index(data[0], key="Floorplan")
    for index, row in enumerate(data[1:]):
        floorplan_cell = row[floorplan_index]
        if floorplan_cell["effectiveValue"]["numberValue"] == 2:  # Floorplan 2
            cell = row[checkouts_index]
            error = {"type": "N/A", "message": f"index: {index}"}
            _set_cell_value(cell, value=error)
    return data


@pytest.fixture
def raw_monthly_cashflows_by_floorplan_data_with_date_null(
    raw_monthly_cashflows_by_floorplan_data,
):
    data = raw_monthly_cashflows_by_floorplan_data
    date_index = _get_cell_index(data[0], key="Date")
    floorplan_index = _get_cell_index(data[0], key="Floorplan")
    for row in data[1:]:
        floorplan_cell = row[floorplan_index]
        if floorplan_cell["effectiveValue"]["numberValue"] == 3:  # Floorplan 3
            date_cell = row[date_index]
            _set_cell_value(date_cell, value="NULL")
    return data


@pytest.fixture
def prepared_monthly_cashflow_by_floorplan():
    cashflows_csv = RESOURCES_DIRECTORY / "monthly_cashflows_by_floorplan.csv"
    data = pd.read_csv(
        cashflows_csv,
        comment="#",
        parse_dates=["month_start_date", "extracted_datetime", "last_updated_datetime"],
    )
    return data


@pytest.fixture
def deals_with_no_previous_cashflows_extraction():
    deals_csv = RESOURCES_DIRECTORY / "cashflows_deals.csv"
    df = pd.read_csv(deals_csv)
    df["MOST_RECENT_SHEET_EXTRACTION_DATETIME"] = None
    df["MOST_RECENT_SHEET_UPDATED_DATETIME"] = None
    df["MOST_RECENT_UNDERWRITING_SHEET_URL"] = None
    return df


@pytest.fixture
def previous_extracted_sheet_updated_datetime():
    dt = datetime.datetime(2021, 4, 21, 17, 35, 00)
    return dt


@pytest.fixture
def deals_with_previous_extraction(
    deals_with_no_previous_cashflows_extraction, previous_extracted_sheet_updated_datetime
):
    deals = deals_with_no_previous_cashflows_extraction

    extracted_datetime = previous_extracted_sheet_updated_datetime + datetime.timedelta(days=1)

    deals["MOST_RECENT_SHEET_EXTRACTION_DATETIME"] = extracted_datetime
    deals["MOST_RECENT_SHEET_UPDATED_DATETIME"] = previous_extracted_sheet_updated_datetime
    deals["MOST_RECENT_UNDERWRITING_SHEET_URL"] = deals["LINK_TO_UNDERWRITING"]
    return deals


def _get_cell_index(cells: List[Dict[str, Any]], key: str):
    values = [cell["formattedValue"].strip() for cell in cells]
    return values.index(key)


def _set_cell_value(cell: Dict[str, Any], value: Union[int, float, str, dict]):
    cell["formattedValue"] = value

    if isinstance(value, str):
        value_type = "stringValue"
    elif isinstance(value, (int, float)):
        value_type = "numberValue"
    elif isinstance(value, dict):
        value_type = "errorValue"
        cell["formattedValue"] = f"#{value['type']}!"
    else:
        raise NotImplementedError(f"Value type is not recognized: {type(value)}!")
    cell["effectiveValue"] = {value_type: value}
    cell["userEnteredValue"] = {value_type: value}


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_no_previous_cashflows_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_monthly_cashflows_by_floorplan_data,
    prepared_monthly_cashflow_by_floorplan,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_cashflows_extraction,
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
    mock_insert_from_df = mocker.patch("dengbase.sonder_snowflake.SonderSnowflake.insert_from_df")

    google_drive_file_data = [
        [
            {
                "id": "unique-spreadsheet-key",
                "webViewLink": "spreadsheet-url",
                "modifiedTime": previous_extracted_sheet_updated_datetime.isoformat(),
            }
        ]
    ]
    mock_google_drive.register(drive_id=drive_folder_id, file_data=google_drive_file_data)

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Monthly Cashflows", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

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
        parse_dates=["month_start_date", "extracted_datetime", "last_updated_datetime"],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_monthly_cashflow_by_floorplan)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"
    pd.testing.assert_frame_equal(kwargs["df"], prepared_monthly_cashflow_by_floorplan)


def test_end_to_end_with_outdated_previous_extraction(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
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
    drive_folder_id = "drive-folder-id"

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
    mock_insert_from_df = mocker.patch("dengbase.sonder_snowflake.SonderSnowflake.insert_from_df")

    google_drive_file_data = [
        [
            {
                "id": "unique-spreadsheet-key",
                "webViewLink": "spreadsheet-url",
                "modifiedTime": extracted_sheet_updated_datetime.isoformat(),
            }
        ]
    ]
    mock_google_drive.register(drive_id=drive_folder_id, file_data=google_drive_file_data)

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Monthly Cashflows", "--drive-id", drive_folder_id],
    )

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
        parse_dates=["month_start_date", "extracted_datetime", "last_updated_datetime"],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_monthly_cashflow_by_floorplan)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_MONTHLY_CASHFLOWS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"
    pd.testing.assert_frame_equal(kwargs["df"], prepared_monthly_cashflow_by_floorplan)


def test_end_to_end_with_up_to_date_previous_extraction(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_previous_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_monthly_cashflows_by_floorplan_data,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-04-23T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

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

    google_drive_file_data = [
        [
            {
                "id": "unique-spreadsheet-key",
                "webViewLink": "spreadsheet-url",
                "modifiedTime": previous_extracted_sheet_updated_datetime.isoformat(),
            }
        ]
    ]
    mock_google_drive.register(drive_id=drive_folder_id, file_data=google_drive_file_data)

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Monthly Cashflows", "--drive-id", drive_folder_id],
    )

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

    area_index = _get_cell_index(cashflow_data[0], key="Sqft")
    for row in cashflow_data[1:]:
        cell = row[area_index]
        _set_cell_value(cell, "")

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
    assert df["surface_area_sqft"].isnull().all()


def test_monthly_cashflows_tolerates_missing_sqm_data(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"
    cashflow_data = raw_monthly_cashflows_by_floorplan_data

    area_index = _get_cell_index(cashflow_data[0], key="Sqft")
    _set_cell_value(cashflow_data[0][area_index], value="Sqm")
    for row in cashflow_data[1:]:
        cell = row[area_index]
        _set_cell_value(cell, "")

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
    assert "surface_area_sqft" in df.columns
    assert "surface_area_sqm" not in df.columns
    assert df["surface_area_sqft"].isnull().all()


def test_monthly_cashflows_converts_sqm_to_sqft(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"
    cashflow_data = raw_monthly_cashflows_by_floorplan_data

    area_index = _get_cell_index(cashflow_data[0], key="Sqft")
    _set_cell_value(cashflow_data[0][area_index], value="Sqm")
    for row in cashflow_data[1:]:
        cell = row[area_index]
        _set_cell_value(cell, 1.0)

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
    assert all(df["surface_area_sqft"] == SQUARE_METRES_TO_SQUARE_FEET)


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
    assert all(df["total_units"] > 0)
    assert len(df) == 120  # two (out of 3) floorplans are valid with 60 months each


def test_monthly_cashflows_ignores_rows_with_blank_stabilized_revpar(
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
    assert all(df["scenario_revpar_index"] > 0)
    assert len(df) == 120  # two (out of 3) floorplans are valid with 60 months each


def test_monthly_cashflows_ignores_rows_where_date_is_null_string(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_data_with_date_null,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_data_with_date_null,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert len(df) == 120  # two (out of 3) floorplans are valid with 60 months each


def test_monthly_cashflows_converts_ignores_dates_with_errors(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_dates_with_errors,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_dates_with_errors,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert len(df) == 120  # two (out of 3) floorplans are valid with 60 months each


def test_monthly_cashflows_converts_sets_values_with_errors_to_none(
    mock_google_sheets,
    raw_monthly_cashflows_by_floorplan_checkouts_with_errors,
    previous_extracted_sheet_updated_datetime,
):
    spreadsheet_url = "https://docs.google.com/spreadsheets/d/unique-spreadsheet-key"

    mock_google_sheets.register(
        spreadsheet_url=spreadsheet_url,
        worksheet_tab_name=MonthlyCashflows.data_tab_name,
        data=raw_monthly_cashflows_by_floorplan_checkouts_with_errors,
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )

    monthly_cashflows = MonthlyCashflows.from_google_sheet(
        deal_id=1, url=spreadsheet_url, google_sheets_reader=mock_google_sheets
    )
    assert isinstance(monthly_cashflows, MonthlyCashflows)

    df = monthly_cashflows.to_dataframe()
    assert len(df) == 180  # No rows were discarded

    checkouts_with_errors = df.loc[df["floorplan"] == 2, "total_checkouts"]
    assert all(checkouts_with_errors.isnull())

    checkouts_without_errors = df.loc[df["floorplan"] != 2, "total_checkouts"]
    assert all(checkouts_without_errors.notnull())
