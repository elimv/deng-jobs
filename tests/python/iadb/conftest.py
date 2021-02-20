import boto3
import configparser
import datetime
import moto
import os
import pandas as pd
import pathlib
import pytest
from dengbase.sonder_snowflake import SonderSnowflake
from textwrap import indent
from typing import IO, Any, Dict, List, NamedTuple, Optional, Tuple

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def test_bucket_name():
    return "test-bucket"


@pytest.fixture
def createdon_datetime():
    createdon_datetime = datetime.datetime(year=2020, month=11, day=5, hour=14, minute=49, second=5)
    return createdon_datetime


@pytest.fixture(autouse=True)
def config_environment(monkeypatch, test_bucket_name):
    monkeypatch.setenv("CONFIG_ENV", "dev")
    monkeypatch.setenv("SNOWFLAKE_DATABASE", "test-snowflake-database")
    monkeypatch.setenv("AIRDNA_SCHEMA", "test-airdna-schema")
    monkeypatch.setenv("S3_BUCKET", test_bucket_name)
    monkeypatch.setenv("INVESTMENT_ANALYSIS_DATABASE", "test-iadb")
    monkeypatch.setenv("SNOWFLAKE_ROLE", "DATA")
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "DATA_ETL")


@pytest.fixture
def sample_data() -> pd.DataFrame:
    csv_filename = "historical_sonder_unit_monthly_performance_input_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return df


@pytest.fixture
def data_with_some_bad_city(sample_data) -> pd.DataFrame:
    csv_filename = "historical_sonder_unit_monthly_performance_bad_city_data.csv"
    csv_file = RESOURCES_DIRECTORY / csv_filename

    datetime_columns = ["MONTH_DATE", "AVAILABILITY_START_DATE", "APPROX_DEAD_DATE"]
    df = pd.read_csv(csv_file, parse_dates=datetime_columns)
    return pd.concat([df, sample_data])


@pytest.fixture
def prepared_data():
    csv_filename = "historical_sonder_unit_monthly_performance_results.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        parse_dates=["MONTH_DATE"],
        comment="#",
    )
    df.columns = [col.lower() for col in df.columns]
    return df


@pytest.fixture
def aggregated_building_data():
    csv_filename = "historical_sonder_building-bed-sleep_monthly_performance_results.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        parse_dates=["report_date"],
        comment="#",
    )
    return df


@pytest.fixture
def seasonality_data():
    df = pd.read_csv(RESOURCES_DIRECTORY / "seasonality_test_data.csv")
    return df.to_dict(orient="records")


@pytest.fixture
def building_data_augmented_with_features(createdon_datetime):
    csv_filename = "sonder_buildings_augmented_with_features_data.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        parse_dates=[
            "FIRST_UNIT_LIVE_DATE",
            "LATEST_UNIT_LIVE_DATE",
            "FIRST_UNIT_APPROX_DEAD_DATE",
            "LATEST_UNIT_APPROX_DEAD_DATE",
            "REPORT_DATE",
            "CREATEDON",
        ],
        comment="#",
    )
    df.columns = [col.lower() for col in df.columns]
    df["createdon"] = createdon_datetime
    return df


@pytest.fixture
def walkscore_data():
    csv_filename = "sonder_building_walkscore_data.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        comment="#",
    )
    return df


@pytest.fixture
def trulia_neighborhood_data():
    csv_filename = "sonder_building_trulia_neighborhood_data.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        comment="#",
    )
    return df


@pytest.fixture
def sonder_airbnb_review_data():
    csv_filename = "sonder_building-bed-sleep_airbnb_ratings_data.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        comment="#",
    )
    return df


@pytest.fixture
def sonder_building_feature_data():
    csv_filename = "sonder_buildings_with_features_data.csv"
    df = pd.read_csv(
        RESOURCES_DIRECTORY / csv_filename,
        comment="#",
    )
    return df


@pytest.fixture
def mocked_sonder_snowflake(mocker, monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", "test-snowflake-user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "test-snowflake-password")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "test-snowflake-account")

    mocker.patch("snowflake.connector.connect")

    sonder_snowflake = SonderSnowflake()

    registered_queries: List[Tuple[str, pd.DataFrame]] = []

    def _side_effect(query: str, *args, **kwargs) -> pd.DataFrame:
        for index, (registered_query, query_result) in enumerate(registered_queries):
            if query == registered_query:
                registered_queries.pop(index)
                break
        else:
            indented_query = indent(query, prefix="    ")
            raise ValueError(f"Query provided has not been registered:\n{indented_query}")
        return query_result

    def register_query_result(
        *,
        query: str,
        df: Optional[pd.DataFrame] = None,
        column_names: Optional[List[str]] = None,
        row_data: Optional[List[Tuple[Any, ...]]] = None,
    ):
        if df is None:
            df = pd.DataFrame(data=row_data, columns=column_names)
        registered_queries.append((query, df))
        mocker.patch("pandas.read_sql_query", side_effect=_side_effect)

    sonder_snowflake.register = register_query_result
    yield sonder_snowflake
    assert len(registered_queries) == 0, "Not all registered queries were executed"


@pytest.fixture
def s3_connection(monkeypatch, test_bucket_name):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    with moto.mock_s3():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=test_bucket_name)

        def _put_string_to_s3(content: str, *, bucket: str, key: str) -> None:
            body = content.encode("utf-8")
            s3.put_object(Bucket=bucket, Key=key, Body=body)

        def _put_dataframe_csv_to_s3(prepared_data: pd.DataFrame, *, bucket: str, key: str) -> None:
            csv_string = prepared_data.to_csv(index=False)
            _put_string_to_s3(csv_string, bucket=bucket, key=key)

        def _put_file_to_s3(fileobj: IO, *, bucket: str, key: str) -> None:
            s3.put_object(Body=fileobj.read(), Bucket=bucket, Key=key)

        def _put_file_path_to_s3(path: str, *, bucket: str, key: str) -> None:
            s3.upload_file(path, Bucket=bucket, Key=key)

        # Bind method to s3 as a convenience
        s3.put_dataframe_to_s3_as_csv = _put_dataframe_csv_to_s3
        s3.put_string_to_s3 = _put_string_to_s3
        s3.put_file_to_s3 = _put_file_to_s3
        s3.put_file_path_to_s3 = _put_file_path_to_s3

        yield s3


@pytest.fixture
def temporary_current_working_directory(tmp_path):
    original_directory = os.getcwd()

    current_working_directory = tmp_path / "test-cwd"
    current_working_directory.mkdir()

    os.chdir(current_working_directory)
    yield
    os.chdir(original_directory)


class AwsCredentials(NamedTuple):
    access_key_id: str
    secret_access_key: str
    session_token: str


@pytest.fixture
def aws_credentials(tmp_path, monkeypatch):
    # Delete any AWS credential environment variables if they already exist
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_SESSION_TOKEN", raising=False)
    monkeypatch.delenv("AWS_SECURITY_TOKEN", raising=False)

    # Create a credentials file that boto will find and read mocked credentials from
    aws_credentials = AwsCredentials(
        access_key_id="testing-access-key",
        secret_access_key="testing-secret",
        session_token="testing-token",
    )

    aws_profile_name = "testing-dev"
    credentials = configparser.ConfigParser()
    credentials[aws_profile_name] = {
        "aws_access_key_id": aws_credentials.access_key_id,
        "aws_secret_access_key": aws_credentials.secret_access_key,
        "aws_session_token": aws_credentials.session_token,
    }

    credentials_file = tmp_path / "credentials"
    with credentials_file.open("w") as ff:
        credentials.write(ff)

    monkeypatch.setenv("AWS_PROFILE", aws_profile_name)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(credentials_file))

    return aws_credentials
