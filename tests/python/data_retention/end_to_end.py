import json
import os
import pytest
import uuid
import yaml
from click.testing import CliRunner
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Generator
from unittest.mock import patch

import python.data_retention.redact_pii as redact_pii_module
from python.data_retention.models import DeletionRequestStatus
from python.data_retention.redact_pii import delete_pii

TEST_TARGET_FILE = "test_target.yaml"
CONFIG_DIR = Path(__file__).parent / "configs"
TARGETS_DIR = CONFIG_DIR / "targets"

CREATOR_ROLE = "BLUESKY_INGESTION_INTEGRATION_TEST_CREATOR"
RUNNER_ROLE = "BLUESKY_INGESTION_INTEGRATION_TEST_RUNNER"

TEST_EMAILS = ["test-user-1@example.com", "other-user@example.com", "third-user@example.com"]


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
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "DATA_XS")


@pytest.fixture()
def sonder_creator_snowflake() -> Generator[SonderSnowflake, Any, None]:
    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        warehouse="DATA_XS",
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=CREATOR_ROLE,
    ) as sonder_snowflake:
        yield sonder_snowflake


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


@pytest.fixture()
def set_up_testing_database(sonder_creator_snowflake, prepare_environment):
    database_name = "DATA_PLATFORM_TESTING"
    helper_schema_name = "pii"
    pii_data_schema_name = "pii_redact_testing"

    sonder_creator_snowflake.execute(f"CREATE TRANSIENT DATABASE {database_name}")
    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT SCHEMA {database_name}.{pii_data_schema_name}"
    )
    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT SCHEMA {database_name}.{helper_schema_name}"
    )

    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT TABLE {database_name}.{helper_schema_name}.deletion_requests ("
        "id VARCHAR(36) NOT NULL,"
        "tags OBJECT NOT NULL,"
        "created_at_utc TIMESTAMP_NTZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),"
        "status VARCHAR NOT NULL DEFAULT 'requested',"
        "status_dt_utc TIMESTAMP_NTZ NOT NULL DEFAULT CURRENT_TIMESTAMP());"
    )

    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT TABLE {database_name}.{helper_schema_name}.deletion_results ("
        "id VARCHAR(36) NOT NULL DEFAULT UUID_STRING(),"
        "request_id VARCHAR(36) NOT NULL,"
        "table_name VARCHAR NOT NULL,"
        "key_columns ARRAY NOT NULL,"
        "pii_columns ARRAY NOT NULL,"
        "row_affected INT NOT NULL DEFAULT 0,"
        "status VARCHAR NOT NULL,"
        "errors VARCHAR,"
        "created_at_utc TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP());"
    )

    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT TABLE {database_name}.{pii_data_schema_name}.USER_HISTORY ("
        "user_id INTEGER,email VARCHAR,first_name VARCHAR,last_name VARCHAR,phone VARCHAR,"
        "created_at TIMESTAMP_NTZ,updated_at TIMESTAMP_NTZ);"
    )

    sonder_creator_snowflake.execute(
        f"CREATE TRANSIENT TABLE {database_name}.{pii_data_schema_name}.EVENT ("
        "event_id INTEGER,email VARCHAR,address VARCHAR,event_type VARCHAR,"
        "event_date TIMESTAMP_NTZ)"
    )

    grants_sql = [
        f"GRANT USAGE ON DATABASE {database_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT USAGE ON SCHEMA {database_name}.{helper_schema_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT USAGE ON SCHEMA {database_name}.{pii_data_schema_name} TO ROLE {RUNNER_ROLE}",
        f"""
            GRANT SELECT, INSERT, UPDATE
            ON ALL TABLES IN SCHEMA {database_name}.{helper_schema_name}
            TO ROLE {RUNNER_ROLE}
        """,
        f"""
            GRANT SELECT, INSERT, UPDATE
            ON ALL TABLES IN SCHEMA {database_name}.{pii_data_schema_name}
            TO ROLE {RUNNER_ROLE}
        """,
    ]
    for grant in grants_sql:
        sonder_creator_snowflake.execute(grant)

    yield database_name, pii_data_schema_name, helper_schema_name

    sonder_creator_snowflake.execute(f"DROP DATABASE {database_name}")


@pytest.fixture()
def set_up_test_data(sonder_creator_snowflake, set_up_testing_database):
    snowflake_database, pii_data_schema_name, _ = set_up_testing_database
    user_history_data = [
        (
            1001,
            TEST_EMAILS[0],
            "Test",
            "User",
            "555-123-4567",
            "2025-01-01 10:00:00",
            "2025-01-01 10:00:00",
        ),
        (
            1002,
            TEST_EMAILS[1],
            "Jane",
            "Doe",
            "555-234-5678",
            "2025-01-02 11:00:00",
            "2025-01-02 11:00:00",
        ),
        (
            1003,
            TEST_EMAILS[2],
            "John",
            "Smith",
            "555-345-6789",
            "2025-01-03 12:00:00",
            "2025-01-03 12:00:00",
        ),
    ]

    for row in user_history_data:
        sonder_creator_snowflake.execute(
            f"INSERT INTO {snowflake_database}.{pii_data_schema_name}.USER_HISTORY\n"
            "(user_id, email, first_name, last_name, phone, created_at, updated_at)\n"
            f"VALUES ({row[0]},'{row[1]}','{row[2]}','{row[3]}','{row[4]}','{row[5]}','{row[6]}');"
        )

    event_data = [
        (2001, TEST_EMAILS[0], "test address", "login", "2025-02-01 10:30:00"),
        (2002, TEST_EMAILS[0], "test address", "search", "2025-02-01 10:35:00"),
        (2003, TEST_EMAILS[1], "test address", "login", "2025-02-02 11:30:00"),
        (2004, TEST_EMAILS[2], "test address", "login", "2025-02-03 12:30:00"),
    ]

    for row in event_data:
        sonder_creator_snowflake.execute(
            f"INSERT INTO {snowflake_database}.{pii_data_schema_name}.EVENT\n"
            "(event_id, email, address, event_type, event_date)\n"
            f"VALUES ({row[0]},'{row[1]}','{row[2]}','{row[3]}','{row[4]}');"
        )


@pytest.fixture()
def set_up_config_files(set_up_testing_database):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TARGETS_DIR.mkdir(parents=True, exist_ok=True)

    snowflake_database, pii_data_schema_name, helper_schema_name = set_up_testing_database

    source_config_path = CONFIG_DIR / "source.yaml"
    source_config = {
        "database": {"development": snowflake_database},
        "schema": helper_schema_name,
        "tables": {
            "deletion_requests": {
                "table_name": "deletion_requests",
                "columns": [
                    "id",
                    "tags",
                    "created_at_utc",
                    "status",
                    "status_dt_utc",
                ],
            },
            "deletion_results": {
                "table_name": "deletion_results",
                "columns": [
                    "id",
                    "request_id",
                    "table_name",
                    "key_columns",
                    "pii_columns",
                    "row_affected",
                    "status",
                    "errors",
                    "created_at_utc",
                ],
            },
        },
    }

    with open(source_config_path, "w") as f:
        yaml.dump(source_config, f)

    target_config_path = TARGETS_DIR / TEST_TARGET_FILE
    test_config = {
        "system_name": "test",
        "development": {
            "database": snowflake_database,
            "schema": pii_data_schema_name,
            "tables": [
                {
                    "table_name": "USER_HISTORY",
                    "key_columns": ["email"],
                    "pii_columns": [
                        {"column_name": "email", "data_type": "string"},
                        {"column_name": "first_name", "data_type": "string"},
                        {"column_name": "last_name", "data_type": "string"},
                        {"column_name": "phone", "data_type": "string"},
                    ],
                },
                {
                    "table_name": "EVENT",
                    "key_columns": ["email"],
                    "pii_columns": [
                        {"column_name": "email", "data_type": "string"},
                        {"column_name": "address", "data_type": "string"},
                    ],
                },
            ],
        },
    }

    with open(target_config_path, "w") as f:
        yaml.dump(test_config, f)

    yield

    if target_config_path.exists():
        target_config_path.unlink()

    if source_config_path.exists():
        source_config_path.unlink()

    try:
        if TARGETS_DIR.exists() and not any(TARGETS_DIR.iterdir()):
            TARGETS_DIR.rmdir()

        if CONFIG_DIR.exists() and not any(CONFIG_DIR.iterdir()):
            CONFIG_DIR.rmdir()
    except Exception:
        pass


def insert_deletion_request(sonder_runner_snowflake, tags, set_up_testing_database):
    """Helper function to insert a deletion request with specific tags"""
    snowflake_database, _, helper_schema_name = set_up_testing_database
    request_id = str(uuid.uuid4())
    tags_json = json.dumps(tags)

    sql = (
        f"INSERT INTO {snowflake_database}.{helper_schema_name}.deletion_requests\n"
        "(id, tags, status)\n"
        f"SELECT '{request_id}', PARSE_JSON('{tags_json}'), 'requested';"
    )

    sonder_runner_snowflake.execute(sql)
    return request_id


def query_request_status(sonder_runner_snowflake, request_id, set_up_testing_database):
    """Helper function to query the status of a deletion request"""
    snowflake_database, _, helper_schema_name = set_up_testing_database
    result = sonder_runner_snowflake.ret_query(
        f"SELECT status FROM {snowflake_database}.{helper_schema_name}.deletion_requests\n"
        f"WHERE id = '{request_id}';"
    )
    if result and len(result) > 0:
        return result[0]["STATUS"]
    return None


def query_deletion_results(sonder_runner_snowflake, request_id, set_up_testing_database):
    """Helper function to query the results of a deletion request"""
    snowflake_database, _, helper_schema_name = set_up_testing_database
    return sonder_runner_snowflake.ret_query(
        f"SELECT * FROM {snowflake_database}.{helper_schema_name}.deletion_results\n"
        f"WHERE request_id = '{request_id}';"
    )


def get_records_counts(sonder_runner_snowflake, email, set_up_testing_database):
    snowflake_database, pii_data_schema_name, _ = set_up_testing_database

    redacted_user_history_count = sonder_runner_snowflake.ret_query(
        f"SELECT COUNT(*) as count FROM {snowflake_database}.{pii_data_schema_name}.USER_HISTORY\n"
        f"WHERE email = '{email}';"
    )[0]["COUNT"]

    redacted_user_events_count = sonder_runner_snowflake.ret_query(
        f"SELECT COUNT(*) as count FROM {snowflake_database}.{pii_data_schema_name}.EVENT\n"
        f"WHERE email = '{email}';"
    )[0]["COUNT"]

    other_users_user_history_count = sonder_runner_snowflake.ret_query(
        f"SELECT COUNT(*) as count FROM {snowflake_database}.{pii_data_schema_name}.USER_HISTORY\n"
        f"WHERE email != '{email}';"
    )[0]["COUNT"]

    other_users_events_count = sonder_runner_snowflake.ret_query(
        f"SELECT COUNT(*) as count FROM {snowflake_database}.{pii_data_schema_name}.EVENT\n"
        f"WHERE email != '{email}';"
    )[0]["COUNT"]

    return {
        "redacted_user_history_count": redacted_user_history_count,
        "redacted_user_events_count": redacted_user_events_count,
        "other_users_user_history_count": other_users_user_history_count,
        "other_users_events_count": other_users_events_count,
    }


def get_rows(sonder_runner_snowflake, email, set_up_testing_database):
    snowflake_database, pii_data_schema_name, _ = set_up_testing_database

    redacted_user_history = sonder_runner_snowflake.ret_query(
        "SELECT DISTINCT email, first_name, last_name, phone\n"
        f"FROM {snowflake_database}.{pii_data_schema_name}.USER_HISTORY\n"
        f"WHERE email = '{email}';"
    )

    redacted_user_events = sonder_runner_snowflake.ret_query(
        f"SELECT DISTINCT email, address FROM {snowflake_database}.{pii_data_schema_name}.EVENT\n"
        f"WHERE email = '{email}';"
    )

    other_users_user_history = sonder_runner_snowflake.ret_query(
        "SELECT DISTINCT email, first_name, last_name, phone\n"
        f"FROM {snowflake_database}.{pii_data_schema_name}.USER_HISTORY\n"
        f"WHERE email != '{email}';"
    )

    other_users_events = sonder_runner_snowflake.ret_query(
        f"SELECT DISTINCT email, address FROM {snowflake_database}.{pii_data_schema_name}.EVENT\n"
        f"WHERE email != '{email}';"
    )

    return {
        "redacted_user_history": redacted_user_history,
        "redacted_user_events": redacted_user_events,
        "other_users_user_history": other_users_user_history,
        "other_users_events": other_users_events,
    }


def test_successful_redaction(
    clear_loggers,
    prepare_environment,
    sonder_creator_snowflake,
    sonder_runner_snowflake,
    set_up_testing_database,
    set_up_test_data,
    set_up_config_files,
):
    # Insert the test data with valid email
    request_id = insert_deletion_request(
        sonder_runner_snowflake, {"email": TEST_EMAILS[0]}, set_up_testing_database
    )

    pre_redaction_records_counts = get_records_counts(
        sonder_runner_snowflake, TEST_EMAILS[0], set_up_testing_database
    )
    runner = CliRunner()

    with patch.object(redact_pii_module, "CONFIG_DIR", CONFIG_DIR), patch.object(
        redact_pii_module, "DELETION_TARGETS_DIR", TARGETS_DIR
    ), patch.object(redact_pii_module, "SOURCE_YAML", CONFIG_DIR / "source.yaml"), patch.object(
        redact_pii_module, "_get_sonder_snowflake", return_value=sonder_runner_snowflake
    ):
        runner.invoke(delete_pii, ["--environment", "development"], catch_exceptions=False)

        # Verify request status is updated to completed
        status = query_request_status(sonder_runner_snowflake, request_id, set_up_testing_database)
        assert status == DeletionRequestStatus.COMPLETED.value

        # Verify deletion results
        results = query_deletion_results(
            sonder_runner_snowflake, request_id, set_up_testing_database
        )
        assert len(results) > 0
        for result_row in results:
            assert result_row["STATUS"] == "success"
            assert result_row["ROW_AFFECTED"] > 0

        # Verify PII was properly redacted
        post_redaction_records_counts = get_records_counts(
            sonder_runner_snowflake, "redacted@example.com", set_up_testing_database
        )

        assert (
            post_redaction_records_counts["redacted_user_history_count"]
            == pre_redaction_records_counts["redacted_user_history_count"]
        )
        assert (
            post_redaction_records_counts["redacted_user_events_count"]
            == pre_redaction_records_counts["redacted_user_events_count"]
        )
        assert (
            post_redaction_records_counts["other_users_user_history_count"]
            == pre_redaction_records_counts["other_users_user_history_count"]
        )
        assert (
            post_redaction_records_counts["other_users_events_count"]
            == pre_redaction_records_counts["other_users_events_count"]
        )

        post_redaction_users_info = get_rows(
            sonder_runner_snowflake, "redacted@example.com", set_up_testing_database
        )

        for row in post_redaction_users_info["redacted_user_events"]:
            assert row["ADDRESS"] == "1 Redacted Street, Redacted City, CA 90210, US"
        for row in post_redaction_users_info["redacted_user_history"]:
            assert row["FIRST_NAME"] == "REDACTED"
            assert row["LAST_NAME"] == "REDACTED"
            assert row["PHONE"] == "000-000-0000"
        for row in post_redaction_users_info["other_users_user_history"]:
            assert row["FIRST_NAME"] != "REDACTED"
            assert row["LAST_NAME"] != "REDACTED"
            assert row["PHONE"] != "000-000-0000"
        for row in post_redaction_users_info["other_users_events"]:
            assert row["ADDRESS"] != "1 Redacted Street, Redacted City, CA 90210, US"


def test_failed_redaction_missing_keys(
    clear_loggers,
    prepare_environment,
    sonder_creator_snowflake,
    sonder_runner_snowflake,
    set_up_testing_database,
    set_up_test_data,
    set_up_config_files,
):
    # Insert test data with missing key (only user_id, no email which is required)
    request_id = insert_deletion_request(
        sonder_runner_snowflake, {"user_id": "12345", "name": "Test User"}, set_up_testing_database
    )

    runner = CliRunner()

    with patch.object(redact_pii_module, "CONFIG_DIR", CONFIG_DIR), patch.object(
        redact_pii_module, "DELETION_TARGETS_DIR", TARGETS_DIR
    ), patch.object(redact_pii_module, "SOURCE_YAML", CONFIG_DIR / "source.yaml"), patch.object(
        redact_pii_module, "_get_sonder_snowflake", return_value=sonder_runner_snowflake
    ):
        runner.invoke(delete_pii, ["--environment", "development"], catch_exceptions=False)

        # Verify request status is updated to error
        status = query_request_status(sonder_runner_snowflake, request_id, set_up_testing_database)
        assert status == DeletionRequestStatus.ERROR.value

        # Verify deletion results show the correct error
        results = query_deletion_results(
            sonder_runner_snowflake, request_id, set_up_testing_database
        )
        assert len(results) > 0

        for result_row in results:
            assert result_row["STATUS"] == "error"
            assert "Missing key tags" in result_row["ERRORS"]
            assert result_row["ROW_AFFECTED"] == 0
