import os
import pytest
import uuid
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Any, Generator

CREATOR_ROLE = "JASOOS_INGESTION_INTEGRATION_TEST_CREATOR"
RUNNER_ROLE = "JASOOS_INGESTION_INTEGRATION_TEST_RUNNER"


@pytest.fixture()
def clear_loggers():
    """Remove handlers from all loggers
    https://github.com/pytest-dev/pytest/issues/5502
    """

    import logging

    loggers = [logging.getLogger()] + list(logging.Logger.manager.loggerDict.values())
    for logger in loggers:
        handlers = getattr(logger, "handlers", [])
        for handler in handlers:
            logger.removeHandler(handler)


@pytest.fixture()
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_SCHEMA", "JASOOS")
    monkeypatch.setenv("SNOWFLAKE_ROLE", CREATOR_ROLE)
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "JASOOS_EVENT_LOG_INGESTION")
    monkeypatch.setenv("SNOWFLAKE_TABLE", "TXN_EVENTS")
    database_name = (
        f"{datetime.now().strftime('%Y%b%dT%Hh%Mm%Ss')}_{str(uuid.uuid4()).split('-')[-1]}"
    )
    monkeypatch.setenv("SNOWFLAKE_DATABASE", f"JASOOS_TEST_{database_name}")


@pytest.fixture()
def sonder_creator_snowflake(prepare_environment):
    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    ) as sonder_snowflake:
        yield sonder_snowflake


@pytest.fixture()
def set_up_testing_database(
    prepare_environment, clear_loggers, sonder_creator_snowflake, monkeypatch
):
    database_name = os.environ["SNOWFLAKE_DATABASE"]
    schema_name = os.environ["SNOWFLAKE_SCHEMA"]
    table_name = os.environ["SNOWFLAKE_TABLE"]
    assert "JASOOS_TEST" in database_name

    create_database_query = f"CREATE TRANSIENT DATABASE {database_name}"
    create_schema_query = f"CREATE TRANSIENT SCHEMA {database_name}.{schema_name}"
    create_table_query = (
        f"CREATE TRANSIENT TABLE {database_name}.{schema_name}.{table_name}"
        "( FILE_NAME VARCHAR(16777216), MESSAGE_ID VARCHAR(16777216), TIMESTAMP VARCHAR(16777216), "
        "TOPIC VARCHAR(16777216), REPORTER VARCHAR(16777216), TAGS VARIANT, "
        "VERSION VARCHAR(16777216), PAYLOAD VARIANT, "
        "LAST_MODIFIED_S3_DATETIME_UTC TIMESTAMP_NTZ(9) )"
    )
    sonder_creator_snowflake.execute(create_database_query)
    sonder_creator_snowflake.execute(create_schema_query)
    sonder_creator_snowflake.execute(create_table_query)
    grants_sql = [
        f"GRANT OWNERSHIP ON DATABASE {database_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT OWNERSHIP ON SCHEMA {database_name}.{schema_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT OWNERSHIP ON TABLE {database_name}.{schema_name}.{table_name} TO ROLE "
        f"{RUNNER_ROLE}",
    ]
    for grant in grants_sql:
        sonder_creator_snowflake.execute(grant)
    monkeypatch.setenv("SNOWFLAKE_ROLE", RUNNER_ROLE)
    yield
    drop_database_query = f"DROP DATABASE {database_name}"
    sonder_creator_snowflake.execute(drop_database_query)


@pytest.fixture()
def sonder_runner_snowflake(monkeypatch) -> Generator[SonderSnowflake, Any, None]:
    monkeypatch.setenv("SNOWFLAKE_USER", os.environ["SNOWFLAKE_CI_TEST_USER"])
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", os.environ["SNOWFLAKE_CI_TEST_PASSWORD"])
    monkeypatch.setenv("SNOWFLAKE_ROLE", RUNNER_ROLE)

    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=RUNNER_ROLE,
        warehouse="DATA_XS",
    ) as sonder_snowflake:
        yield sonder_snowflake
