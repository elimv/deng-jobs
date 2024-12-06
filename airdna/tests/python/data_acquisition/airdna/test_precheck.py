import boto3
import click.testing
import pandas as pd
import pytest
from datetime import datetime, timedelta
from moto import mock_aws
from pytest_snowflake.mock_snowflake import MockSnowflake

from airdna.python.data_acquisition.airdna.precheck import ARCHIVE_PREFIX, WORKING_PREFIX
from airdna.python.data_acquisition.airdna.precheck import main as pre_check_command

S3_BUCKET = "test_bucket_name"
DEST_DATABASE = "test_database"

file_types = {
    "calendar_snapshots": "daily_calendars_new",
    "daily_properties": "daily_properties_new",
}

yesterday_market_list = ["atlanta", "austin", "dubai", "london"]
today_new_market_list = ["newyork", "toronto"]

calendar_file_pattern = "sonder_{city_name}_forward_{date_with_dash}.csv"
property_file_pattern = "sonder_{city_name}_property_extended_{date_with_dash}.csv"


@pytest.fixture
def create_mock_s3():
    with mock_aws():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket=S3_BUCKET)
        yield s3


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", "user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("CONFIG_ENV", "dev")


def get_s3_file_name(file_type: str, city_name: str, date_with_dash: str):
    if file_type == "daily_calendars_new":
        return calendar_file_pattern.replace("{city_name}", city_name).replace(
            "{date_with_dash}", date_with_dash
        )
    elif file_type == "daily_properties_new":
        return property_file_pattern.replace("{city_name}", city_name).replace(
            "{date_with_dash}", date_with_dash
        )
    else:
        raise ValueError(f"Unknown file type: '{file_type}'")


def generate_archive_files_in_s3(
    my_mock_s3, tmp_dir, file_type: str, city_name: str, date: datetime
):
    date_dash_str = date.strftime("%Y-%m-%d")
    file_name = get_s3_file_name(file_type, city_name, date_dash_str)
    object_name = ARCHIVE_PREFIX + f"/{file_type}/{date_dash_str}/{file_name}"
    source_file = tmp_dir / "source.txt"
    source_file.write_text("testing content")
    my_mock_s3.upload_file(source_file.as_posix(), S3_BUCKET, object_name)


def generate_working_files_in_s3(
    my_mock_s3, tmp_dir, file_type: str, city_name: str, date: datetime
):
    date_dash_str = date.strftime("%Y-%m-%d")
    file_name = get_s3_file_name(file_type, city_name, date_dash_str)
    object_name = WORKING_PREFIX + f"/{file_type}/{file_name}"
    source_file = tmp_dir / "source.txt"
    source_file.write_text("testing content")
    my_mock_s3.upload_file(source_file.as_posix(), S3_BUCKET, object_name)


def generate_markets(file_type: str, check_time: datetime):
    data = [
        {
            "NAME": "atlanta",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-01 00:00:00",
        },
        {
            "NAME": "austin",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-01 00:00:00",
        },
        {
            "NAME": "dubai",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-01 00:00:00",
        },
        {
            "NAME": "london",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-01 00:00:00",
        },
        {
            "NAME": "newyork",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-02 18:00:00",
        },
        {
            "NAME": "toronto",
            "FILE_TYPE": file_type,
            "CREATED_DATETIME_UTC": "2022-01-02 18:00:00",
        },
    ]
    df = pd.DataFrame(data=data)
    df["CREATED_DATETIME_UTC"] = pd.to_datetime(df["CREATED_DATETIME_UTC"])
    return df[df.CREATED_DATETIME_UTC <= check_time]


def _set_up_snowflake_mocking(
    snowfake: MockSnowflake, date: datetime, file_type: str, result_set: pd.DataFrame
):
    date_str = date.strftime("%Y-%m-%d")
    query = (
        f"SELECT file_type, name FROM airdna_monitoring.markets WHERE file_type = '{file_type}'"
        f" and created_datetime_utc <= '{date_str}';"
    )
    snowfake.register_query_from_dataframe(query, dataframe=result_set)


def _run_comparer_cli(file_type):
    runner = click.testing.CliRunner()
    result = runner.invoke(
        pre_check_command,
        [
            f"--check-type={file_type}",
            f"--bucket={S3_BUCKET}",
            f"--database={DEST_DATABASE}",
        ],
    )
    return result


def test_daily_files_check_with_invalid_check_type_fail():
    runner = click.testing.CliRunner()
    result = runner.invoke(
        pre_check_command,
        [
            "--check-type=calendar_snapshots",
            f"--database={DEST_DATABASE}",
        ],
    )
    assert "Error: Invalid value for '--check-type'" in result.output
    assert result.exit_code != 0


def test_daily_files_check_with_missing_required_option_fail():
    runner = click.testing.CliRunner()
    result = runner.invoke(
        pre_check_command,
        [
            "--check-type=missing_markets",
            f"--database={DEST_DATABASE}",
        ],
    )
    assert "Error: Missing option '--bucket'" in result.output
    assert result.exit_code != 0


@pytest.mark.freeze_time("2022-01-02 10:00:00")
def test_daily_files_check_success(
    create_mock_s3, prepare_environment, monkeypatch, snowfake, tmp_path
):
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    for file_type_key in file_types.keys():
        data = generate_markets(file_type_key, yesterday)
        _set_up_snowflake_mocking(snowfake, yesterday, file_type_key, data)
        for _, row in data.iterrows():
            generate_archive_files_in_s3(
                create_mock_s3, tmp_path, file_types[file_type_key], row["NAME"], yesterday
            )
    result = _run_comparer_cli("missing_markets")
    assert result.exit_code == 0


@pytest.mark.freeze_time("2022-01-02 10:00:00")
def test_daily_files_check_when_add_new_market_success(
    create_mock_s3, prepare_environment, monkeypatch, snowfake, tmp_path
):
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    for file_type_key in file_types.keys():
        data = generate_markets(file_type_key, yesterday)
        _set_up_snowflake_mocking(snowfake, yesterday, file_type_key, data)
        for _, row in data.iterrows():
            if row["NAME"] not in today_new_market_list:
                generate_archive_files_in_s3(
                    create_mock_s3, tmp_path, file_types[file_type_key], row["NAME"], yesterday
                )
    result = _run_comparer_cli("missing_markets")
    assert result.exit_code == 0


@pytest.mark.freeze_time("2022-01-02 10:00:00")
def test_daily_files_check_missing_market_fail(
    create_mock_s3, prepare_environment, monkeypatch, snowfake, tmp_path
):
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    for file_type_key in file_types.keys():
        data = generate_markets(file_type_key, yesterday)
        _set_up_snowflake_mocking(snowfake, yesterday, file_type_key, data)
    result = _run_comparer_cli("missing_markets")
    assert result.exit_code != 0


@pytest.mark.freeze_time("2022-01-02 10:00:00")
def test_daily_files_check_file_name_success(
    create_mock_s3, prepare_environment, monkeypatch, snowfake, tmp_path
):
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    for file_type_key in file_types.keys():
        data = generate_markets(file_type_key, yesterday)
        _set_up_snowflake_mocking(snowfake, yesterday, file_type_key, data)
        for _, row in data.iterrows():
            if row["NAME"] not in today_new_market_list:
                generate_working_files_in_s3(
                    create_mock_s3, tmp_path, file_types[file_type_key], row["NAME"], yesterday
                )
    result = _run_comparer_cli("file_name")
    assert result.exit_code == 0


@pytest.mark.freeze_time("2022-01-02 10:00:00")
def test_daily_files_check_file_name_with_non_subscribed_market_failed(
    create_mock_s3, prepare_environment, monkeypatch, snowfake, tmp_path
):
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    for file_type_key in file_types.keys():
        data = generate_markets(file_type_key, yesterday)
        _set_up_snowflake_mocking(snowfake, yesterday, file_type_key, data)
        for _, row in data.iterrows():
            if row["NAME"] not in today_new_market_list:
                generate_working_files_in_s3(
                    create_mock_s3, tmp_path, file_types[file_type_key], row["NAME"], yesterday
                )
    generate_working_files_in_s3(
        create_mock_s3, tmp_path, "daily_properties_new", "tokyo", yesterday
    )
    result = _run_comparer_cli("file_name")
    assert result.exit_code != 0
