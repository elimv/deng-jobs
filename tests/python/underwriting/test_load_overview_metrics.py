import datetime
import gzip
import io
import json
import pandas as pd
import pathlib
import pytest
from click.testing import CliRunner

import python.underwriting.queries as underwriting_queries
from python.underwriting import load_data_from_underwriting_sheets as load_underwriting_data
from python.underwriting.underwriting_data_types.overview_metrics import OverviewMetrics

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def raw_overview_metrics_data():
    cashflows_json_gzipped = RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets.json.gz"
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)
    return data


@pytest.fixture
def raw_overview_metrics_data_with_errors():
    cashflows_json_gzipped = (
        RESOURCES_DIRECTORY / "raw_overview_metrics_from_google_sheets_with_errors.json.gz"
    )
    with gzip.open(cashflows_json_gzipped, "r") as ff:
        data = json.load(ff)
    return data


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


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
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
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Overview Metrics"],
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
        ],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_overview_metrics)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify S3 files were loaded to snowflake
    args, kwargs = mock_load_csv_from_s3.call_args
    assert kwargs["s3_bucket"] == test_bucket_name
    assert kwargs["s3_key"] == csv_file_s3_key


def test_end_to_end_with_null_value(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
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
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Overview Metrics"],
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
        ],
    )
    pd.testing.assert_frame_equal(retrieved_df, prepared_overview_metrics)

    # Verify Snowflake
    first_query_executed, first_query_params = mocked_sonder_snowflake.queries_executed[0]
    assert underwriting_queries.CREATE_OVERVIEW_METRICS_TABLE_SQL == first_query_executed

    # Verify S3 files were loaded to snowflake
    args, kwargs = mock_load_csv_from_s3.call_args
    assert kwargs["s3_bucket"] == test_bucket_name
    assert kwargs["s3_key"] == csv_file_s3_key


def test_end_to_end_skips_sheets_containing_errors_in_data_cells(
    s3_connection,
    mocked_sonder_snowflake,
    mock_google_sheets,
    mocker,
    freezer,
    deals_with_no_previous_metrics_extraction,
    previous_extracted_sheet_updated_datetime,
    raw_overview_metrics_data_with_errors,
    prepared_overview_metrics,
    test_bucket_name,
    test_iadb_database_name,
):
    timestamp = "2021-06-21T14:00:00"
    freezer.move_to(timestamp)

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
        last_updated_datetime=previous_extracted_sheet_updated_datetime,
    )
    mock_load_csv_from_s3 = mocker.patch(
        "dengbase.sonder_snowflake.SonderSnowflake.load_csv_from_s3"
    )
    mocker.patch("time.sleep")

    runner = CliRunner()
    result = runner.invoke(
        load_underwriting_data.main,
        ["--underwriting-data", "Overview Metrics"],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    # Check S3 bucket
    response = s3_connection.list_objects_v2(Bucket=test_bucket_name)
    assert response["KeyCount"] == 0

    # Verify no S3 files were loaded to snowflake
    mock_load_csv_from_s3.assert_not_called()
