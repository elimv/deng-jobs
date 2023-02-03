import copy
import datetime
import gzip
import io
import json
import numpy as np
import pandas as pd
import pathlib
import pytest
import re
from click.testing import CliRunner
from unittest.mock import MagicMock

import python.underwriting.queries as underwriting_queries
from python.underwriting import load_data_from_underwriting_sheets as load_underwriting_data
from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types.overview_metrics import OverviewMetrics

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def raw_overview_metrics_data():
    cashflows_json_gzipped = RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets.json.gz"
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def raw_overview_metrics_data_with_additional_ffe_fields(raw_overview_metrics_data):
    addtional_json_file = (
        RESOURCES_DIRECTORY / "additional_ffe_fields_for_raw_overview_metrics.json"
    )
    with open(addtional_json_file, "r") as ff:
        additional_ffe_data = json.load(ff)
    return raw_overview_metrics_data + additional_ffe_data


@pytest.fixture
def raw_overview_metrics_data_with_errors():
    overview_metrics_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets_with_errors.json.gz"
    )
    with gzip.open(overview_metrics_json_gzipped, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def raw_overview_metrics_data_with_duplicate():
    overview_metrics_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets_with_duplicate.json.gz"
    )
    with gzip.open(overview_metrics_json_gzipped, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def raw_overview_metrics_data_missing_abatement_schedule_fields():
    cashflows_json_gzipped = RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets.json.gz"
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)

    data_without_abatement_schedule = [
        row for row in data if not row[1]["formattedValue"].startswith("Abatement_Schedule")
    ]
    return data_without_abatement_schedule


@pytest.fixture
def raw_overview_metrics_data_with_invalid_date():
    cashflows_json_gzipped = RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets.json.gz"
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)

    data_with_invalid_date = copy.deepcopy(data)

    incorrectly_inputted_date_string = "10/12/0222"
    incorrectly_inputted_date_integer = -612591
    gm_review_date_row = [
        {
            "effectiveValue": {"stringValue": "Administrative"},
            "formattedValue": "Administrative",
            "userEnteredValue": {"stringValue": "Administrative"},
        },
        {
            "effectiveValue": {"stringValue": "GM Last Reviewed Date"},
            "formattedValue": "GM Last Reviewed Date",
            "userEnteredValue": {"stringValue": "GM Last Reviewed Date"},
        },
        {
            "effectiveValue": {"numberValue": incorrectly_inputted_date_integer},
            "formattedValue": incorrectly_inputted_date_string,
            "userEnteredValue": {"numberValue": incorrectly_inputted_date_integer},
        },
    ]

    data_with_invalid_date.append(gm_review_date_row)

    return data_with_invalid_date


@pytest.fixture
def prepared_overview_metrics():
    metrics_csv = RESOURCES_DIRECTORY / "exported_overview_metrics.csv"
    data = pd.read_csv(
        metrics_csv,
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )
    return data


@pytest.fixture
def prepared_overview_metrics_with_additional_ffe_fields():
    metrics_csv = RESOURCES_DIRECTORY / "exported_overview_metrics_with_additional_ffe_fields.csv"
    data = pd.read_csv(
        metrics_csv,
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "ffe_refresh_first_occurrence_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )
    return data


@pytest.fixture
def deals_with_no_previous_metrics_extraction():
    deals_csv = RESOURCES_DIRECTORY / "metrics_deals.csv"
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
def datadog(mocker, monkeypatch):
    monkeypatch.setenv("DATA_ENG_DATADOG_APP_KEY", "app key")
    monkeypatch.setenv("DATA_ENG_DATADOG_API_KEY", "api key")
    mocked_datadog = MagicMock()
    mocker.patch.object(load_underwriting_data, "DatadogHook", return_value=mocked_datadog)
    return mocked_datadog


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data,
    prepared_overview_metrics,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data,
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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    # Check S3 bucket
    csv_file_s3_key = (
        f"underwriting_models/results/deal-id_43514/overview_metrics_43514_{timestamp}.csv"
    )
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=csv_file_s3_key,
    )
    retrieved_df = pd.read_csv(
        retrieved_data["Body"],
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_overview_metrics)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"

    # None and NaT values get read in as nan
    df = kwargs["df"].replace({None: np.nan, pd.NaT: np.nan})
    pd.testing.assert_frame_equal(df, prepared_overview_metrics)


def test_end_to_end_with_additional_ffe_fields(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_with_additional_ffe_fields,
    prepared_overview_metrics_with_additional_ffe_fields,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data_with_additional_ffe_fields,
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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    # Check S3 bucket
    csv_file_s3_key = (
        f"underwriting_models/results/deal-id_43514/overview_metrics_43514_{timestamp}.csv"
    )
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=csv_file_s3_key,
    )
    retrieved_df = pd.read_csv(
        retrieved_data["Body"],
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "ffe_refresh_first_occurrence_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )
    pd.testing.assert_frame_equal(
        retrieved_df, prepared_overview_metrics_with_additional_ffe_fields
    )

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"

    # None and NaT values get read in as nan
    df = kwargs["df"].replace({None: np.nan, pd.NaT: np.nan})
    pd.testing.assert_frame_equal(df, prepared_overview_metrics_with_additional_ffe_fields)


def test_end_to_end_with_null_value(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data,
    prepared_overview_metrics,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    field_to_change = "Booking.com Location Score"
    index = [row[1]["formattedValue"] for row in raw_overview_metrics_data].index(field_to_change)
    raw_overview_metrics_data[index][2] = {
        "effectiveValue": {"stringValue": "N/A"},
        "formattedValue": "N/A",
        "userEnteredValue": {"stringValue": "N/A"},
    }
    prepared_overview_metrics["bookingcom_location_score"] = float("nan")

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data,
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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    # Check S3 bucket
    csv_file_s3_key = (
        f"underwriting_models/results/deal-id_43514/overview_metrics_43514_{timestamp}.csv"
    )
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=csv_file_s3_key,
    )
    body = retrieved_data["Body"].read().decode("utf8")
    buffer = io.StringIO(body)
    retrieved_df = pd.read_csv(
        buffer,
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_overview_metrics)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"

    # None and NaT values get read in as nan
    df = kwargs["df"].replace({None: np.nan, pd.NaT: np.nan})
    pd.testing.assert_frame_equal(df, prepared_overview_metrics)


def test_end_to_end_skips_sheets_containing_errors_in_data_cells(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    datadog,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_with_errors,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data_with_errors,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )
    mocker.patch("time.sleep")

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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    assert datadog.send_event.call_count == 1
    call_args, call_kwargs = datadog.send_event.call_args_list[0]
    assert call_kwargs["title"] == "Error extracting Underwriting Data"
    assert re.match(
        r"The Underwriting model [^ ]+ contains a cell with an error:.*",
        call_kwargs["description"],
    )

    # Check S3 bucket
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name)
    assert response["KeyCount"] == 0

    # Verify no S3 files were loaded to snowflake
    mock_load_csv_from_s3.assert_not_called()


def test_end_to_end_skips_sheets_containing_duplicate(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    datadog,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_with_duplicate,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data_with_duplicate,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )
    mocker.patch("time.sleep")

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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    assert datadog.send_event.call_count == 1
    call_args, call_kwargs = datadog.send_event.call_args_list[0]
    assert call_kwargs["title"] == "Error extracting Underwriting Data"
    assert re.match(
        r"The cells data in Underwriting model [^ ]+ is not valid:.*",
        call_kwargs["description"],
    )

    # Check S3 bucket
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name)
    assert response["KeyCount"] == 0

    # Verify no S3 files were loaded to snowflake
    mock_load_csv_from_s3.assert_not_called()


def test_end_to_end_tolerates_sheet_missing_field_in_overview_metrics_tab(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_missing_abatement_schedule_fields,
    prepared_overview_metrics,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data_missing_abatement_schedule_fields,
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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    # Check S3 bucket
    csv_file_s3_key = (
        f"underwriting_models/results/deal-id_43514/overview_metrics_43514_{timestamp}.csv"
    )
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key=csv_file_s3_key,
    )
    retrieved_df = pd.read_csv(
        retrieved_data["Body"],
        comment="#",
        parse_dates=[
            "expected_lease_commencement_date",
            "initial_term_expiration_date",
            "floorplan1_lease_commencement_date",
            "curve_implementation_date",
            "extracted_datetime",
            "last_updated_datetime",
        ],
    )

    expected_columns = [
        col for col in prepared_overview_metrics.columns if not col.startswith("abatement_schedule")
    ]
    expected_df = prepared_overview_metrics[expected_columns]
    pd.testing.assert_frame_equal(retrieved_df, expected_df)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify data were loaded to snowflake
    args, kwargs = mock_insert_from_df.call_args
    assert kwargs["if_exists"] == "append"

    # None and NaT values get read in as nan
    df = kwargs["df"].replace({None: np.nan, pd.NaT: np.nan})
    pd.testing.assert_frame_equal(df, expected_df)


def test_end_to_end_skips_sheets_containing_invalid_dates(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mock_google_drive,
    mocker,
    freezer,
    datadog,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_with_invalid_date,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)
    drive_folder_id = "drive-folder-id"

    mocked_sonder_snowflake.allow_non_registered_queries = True
    mocked_sonder_snowflake.register_query_from_dataframe(
        query=underwriting_queries.UNDERWRITING_DEALS_SQL,
        dataframe=deals_with_no_previous_metrics_extraction,
        params=(f"{test_iadb_database_name}.IA_FORECASTING.UNDERWRITING_MODEL_OVERVIEW_METRICS",),
    )

    mock_google_sheets.register(
        spreadsheet_url="https://docs.google.com/spreadsheets/d/unique-spreadsheet-key",
        worksheet_tab_name=OverviewMetrics.data_tab_name,
        data=raw_overview_metrics_data_with_invalid_date,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )
    mocker.patch("time.sleep")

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
        ["--underwriting-data", "Overview Metrics", "--drive-id", drive_folder_id],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    assert datadog.send_event.call_count == 1
    call_args, call_kwargs = datadog.send_event.call_args_list[0]
    assert call_kwargs["title"] == "Error extracting Underwriting Data"
    assert re.match(
        r"The Underwriting model [^ ]+ contains an invalid value in field "
        r"'GM Last Reviewed Date':.*",
        call_kwargs["description"],
    )

    # Check S3 bucket
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name)
    assert response["KeyCount"] == 0

    # Verify no S3 files were loaded to snowflake
    mock_load_csv_from_s3.assert_not_called()


def test_overview_metrics_cleans_url_in_model_version_text_field_by_extracting_hyperlink_label(
    mocker,
):
    cells = [
        [
            Cell(value="Category", formatted_value="Category", link=None, error=None),
            Cell(value="Field", formatted_value="Field", link=None, error=None),
            Cell(value="Data", formatted_value="Data", link=None, error=None),
        ],
        [
            Cell(
                value="Model Maintenance",
                formatted_value="Model Maintenance",
                link=None,
                error=None,
            ),
            Cell(value="Model Version", formatted_value="Model Version", link=None, error=None),
            Cell(value="V 1.66", formatted_value="V 1.66", link="#gid=667945256", error=None),
        ],
    ]

    overview_metrics = OverviewMetrics(
        deal_id=1,
        spreadsheet_url="url",
        last_updated_datetime=datetime.datetime(2023, 1, 1, 0, 0, 0),
    )
    mocker.patch.object(overview_metrics, "from_google_sheet")

    overview_metrics.load_data_from_cells(cells)
    df = overview_metrics.to_dataframe()
    assert df["model_version"][0] == "V 1.66"
