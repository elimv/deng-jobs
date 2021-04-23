import boto3
import moto
import os
import pandas as pd
import pytest
from dengbase.sonder_snowflake import SonderSnowflake
from textwrap import indent
from typing import IO, Any, Dict, List, NamedTuple, Optional, Tuple


@pytest.fixture
def test_bucket_name():
    return "test-bucket"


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
def mocked_sonder_snowflake(mocker, monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", "test-snowflake-user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "test-snowflake-password")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "test-snowflake-account")

    mocker.patch("snowflake.connector.connect")

    sonder_snowflake = SonderSnowflake()

    registered_queries: List[Tuple[str, pd.DataFrame]] = []

    def _fake_query(query: str, *args, **kwargs) -> pd.DataFrame:
        for index, (registered_query, query_result) in enumerate(registered_queries):
            if query == registered_query:
                registered_queries.pop(index)
                break
        else:
            indented_query = indent(query, prefix="    ")
            raise ValueError(f"Query provided has not been registered:\n{indented_query}")
        return query_result

    def _return_nothing(query: str, *args, **kwargs) -> None:
        _fake_query(query, *args, **kwargs)

    def _return_dataframe(query: str, *args, **kwargs) -> pd.DataFrame:
        return _fake_query(query, *args, **kwargs)

    def _return_dict(query: str, *args, **kwargs) -> Dict[str, Any]:
        df = _fake_query(query, *args, **kwargs)
        return df.to_dict(orient="records")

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
        mocker.patch(
            "dengbase.sonder_snowflake.SonderSnowflake.execute", side_effect=_return_nothing
        )
        mocker.patch(
            "dengbase.sonder_snowflake.SonderSnowflake.ret_query", side_effect=_return_dict
        )
        mocker.patch("pandas.read_sql_query", side_effect=_return_dataframe)

    sonder_snowflake.register = register_query_result
    yield sonder_snowflake
    assert len(registered_queries) == 0, "Not all registered queries were executed"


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


@pytest.fixture(autouse=True)
def set_aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-key")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-session-token")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "test-security-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def s3_connection(set_aws_environment_variables, test_bucket_name):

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
def aws_credentials(set_aws_environment_variables, monkeypatch):
    # Create a credentials file that boto will find and read mocked credentials from
    aws_credentials = AwsCredentials(
        access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        session_token=os.environ["AWS_SECURITY_TOKEN"],
    )
    return aws_credentials
