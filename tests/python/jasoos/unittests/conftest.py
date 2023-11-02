import os
import pytest


@pytest.fixture(autouse=True)
def mock_snowflake_calls(mocker):
    mocker.patch("python.jasoos.async_snowflake.async_snowflake_loader.write_pandas")
    mocker.patch(
        "python.jasoos.ingest_s3_event_log_to_snowflake._insert_new_records_from_staging_table"
    )
    mocker.patch("python.jasoos.ingest_s3_event_log_to_snowflake._create_staging_table")


@pytest.fixture(autouse=True)
def set_aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-key")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-session-token")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "test-security-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "account")
    monkeypatch.setenv("SNOWFLAKE_USER", "user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("SNOWFLAKE_SCHEMA", "JASOOS")
    monkeypatch.setenv("SNOWFLAKE_ROLE", "role")
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "warehouse")
    monkeypatch.setenv("SNOWFLAKE_TABLE", "TXN_EVENTS")


@pytest.fixture
def last_modified_query():
    return (
        f"SELECT reporter, topic, version, MAX(LAST_MODIFIED_S3_DATETIME_UTC) AS MAX_DATE "
        f"FROM {os.environ['SNOWFLAKE_TABLE']} "
        f"WHERE LAST_MODIFIED_S3_DATETIME_UTC IS NOT NULL "
        f"GROUP BY reporter, topic, version"
    )
