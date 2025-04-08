import datetime
import pytest
from dengbase.sonder_snowflake import SonderSnowflake
from pytest_snowflake.mock_snowflake import MockSnowflake
from unittest.mock import MagicMock, patch

from python.data_retention.errors import SnowflakeError
from python.data_retention.models import (
    DeletionRequest,
    DeletionRequestStatus,
    DeletionTarget,
    PiiColumn,
    SnowflakeTable,
    TargetDeletion,
    TargetDeletionResultStatus,
)
from python.data_retention.redact_pii import (
    execute_target_deletion,
    get_deletion_requests_from_snowflake,
)


@pytest.mark.parametrize("environment", ["development", "production"])
def test_select_requests_from_snowflake(snowfake: MockSnowflake, source_config, environment):
    deletion_request_table = SnowflakeTable(
        database=source_config["database"][environment],
        schema=source_config["schema"],
        table_name=source_config["tables"]["deletion_requests"]["table_name"],
        columns=source_config["tables"]["deletion_requests"]["columns"],
    )

    test_data = [
        {
            "id": "request-1",
            "tags": {"email": "test@example.com"},
            "created_at_utc": datetime.datetime(2025, 4, 1, 10, 0, 0),
            "status": "requested",
            "status_dt_utc": datetime.datetime(2025, 4, 1, 10, 0, 0),
        },
        {
            "id": "request-2",
            "tags": {"email": "another@example.com"},
            "created_at_utc": datetime.datetime(2025, 4, 1, 11, 0, 0),
            "status": "error",
            "status_dt_utc": datetime.datetime(2025, 4, 1, 11, 0, 0),
        },
    ]

    expected_sql = (
        "SELECT id,tags,created_at_utc,status,status_dt_utc\n"
        f"FROM DATA_PLATFORM_{environment.upper()}.pii.deletion_requests\n"
        "WHERE status IN ('requested','error');"
    )

    snowfake.register_query_from_data(query=expected_sql, data=test_data)

    DeletionRequest.requests_from_snowflake(
        DeletionRequest,
        sonder_snowflake=SonderSnowflake(),
        deletion_requests_table_info=deletion_request_table,
        request_statuses=[DeletionRequestStatus.REQUESTED, DeletionRequestStatus.ERROR],
    )


def test_execute_deletion_query(snowfake: MockSnowflake, source_config):
    deletion_request = DeletionRequest(
        id="test-request-id",
        tags={"email": "user@example.com", "user_id": "123"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_target = DeletionTarget(
        system_name="test-target",
        database="test_db",
        schema="test_schema",
        table="test_table",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
        ],
    )

    target_deletion = TargetDeletion(
        deletion_request=deletion_request,
        target=deletion_target,
    )

    expected_query = (
        "UPDATE test_db.test_schema.test_table\n"
        "SET email = 'redacted@example.com',name = 'REDACTED'\n"
        "WHERE email = 'user@example.com';"
    )

    snowfake.register_query_from_data(query=expected_query, data=[])

    sonder_snowflake = SonderSnowflake()

    sonder_snowflake.execute(target_deletion.sql)


@pytest.mark.parametrize(
    "status",
    [
        DeletionRequestStatus.COMPLETED.value,
        DeletionRequestStatus.ERROR.value,
    ],
)
def test_deletion_request_update_status_to_snowflake(
    snowfake: MockSnowflake, source_config, status
):
    deletion_request = DeletionRequest(
        id="test-request",
        tags={"email": "user@example.com"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_request_table = SnowflakeTable(
        database=source_config["database"]["development"],
        schema=source_config["schema"],
        table_name=source_config["tables"]["deletion_requests"]["table_name"],
        columns=source_config["tables"]["deletion_requests"]["columns"],
    )

    update_sql = (
        f"UPDATE DATA_PLATFORM_DEVELOPMENT.pii.deletion_requests\n"
        f"SET status = '{status}', status_dt_utc = CURRENT_TIMESTAMP()\n"
        f"WHERE id = 'test-request'"
    )

    snowfake.register_query_from_data(query=update_sql, data=[])

    deletion_request.update_status_to_snowflake(
        sonder_snowflake=SonderSnowflake(),
        status=status,
        deletion_request_table_info=deletion_request_table,
    )


@pytest.mark.parametrize(
    "status,rows_affected,error",
    [
        (TargetDeletionResultStatus.SUCCESS.value, 0, None),
        (TargetDeletionResultStatus.ERROR.value, None, "Error message test."),
    ],
)
def test_log_deletion_into_snowflake(
    snowfake: MockSnowflake, source_config, status, rows_affected, error
):
    deletion_request = DeletionRequest(
        id="test-request-id",
        tags={"email": "user@example.com", "user_id": "123"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_target = DeletionTarget(
        system_name="test-target",
        database="test_db",
        schema="test_schema",
        table="test_table",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
        ],
    )
    target_deletion = TargetDeletion(
        deletion_request=deletion_request,
        target=deletion_target,
        rows_affected=rows_affected,
        error=error,
        status=status,
    )

    deletion_result_table = SnowflakeTable(
        database=source_config["database"]["development"],
        schema=source_config["schema"],
        table_name=source_config["tables"]["deletion_results"]["table_name"],
        columns=source_config["tables"]["deletion_requests"]["columns"],
    )

    pii_column_names_array = ", ".join(
        [f"'{column.name}'" for column in target_deletion.target.pii_columns]
    )
    key_column_names_array = ", ".join(
        [f"'{column_name}'" for column_name in target_deletion.target.key_columns]
    )
    error_value = "NULL" if target_deletion.error is None else f"'{target_deletion.error}'"
    row_affected = 0 if target_deletion.rows_affected is None else target_deletion.rows_affected

    insert_sql = (
        f"INSERT INTO {deletion_result_table.get_table_fqn()}\n"
        f"(request_id, table_name, key_columns, pii_columns, row_affected, status, errors)\n"
        f"VALUES ('{target_deletion.deletion_request.id}','{target_deletion.target.table_fqn}'"
        f",ARRAY_CONSTRUCT({key_column_names_array}),ARRAY_CONSTRUCT({pii_column_names_array}),"
        f"{row_affected},'{target_deletion.status}','{error_value}');"
    )

    snowfake.register_query_from_data(query=insert_sql, data=[])

    target_deletion.log_deletion_into_snowflake(
        sonder_snowflake=SonderSnowflake(),
        deletion_results_table_info=deletion_result_table,
    )


@patch("python.data_retention.redact_pii._get_sonder_snowflake")
def test_get_deletion_requests_from_snowflake(snowfake: MockSnowflake, source_config):
    deletion_request_table = SnowflakeTable(
        database=source_config["database"]["development"],
        schema=source_config["schema"],
        table_name=source_config["tables"]["deletion_requests"]["table_name"],
        columns=source_config["tables"]["deletion_requests"]["columns"],
    )

    expected_requests = [
        DeletionRequest(
            id="request-1",
            tags={"email": "test1@example.com"},
            request_dt_utc=datetime.datetime(2025, 4, 1, 10, 0, 0),
            status="requested",
            status_dt_utc=datetime.datetime(2025, 4, 1, 10, 0, 0),
        ),
        DeletionRequest(
            id="request-2",
            tags={"email": "test2@example.com"},
            request_dt_utc=datetime.datetime(2025, 4, 1, 11, 0, 0),
            status="error",
            status_dt_utc=datetime.datetime(2025, 4, 1, 11, 0, 0),
        ),
    ]

    with patch(
        "python.data_retention.models.DeletionRequest.requests_from_snowflake"
    ) as mock_requests_from_snowflake:
        mock_requests_from_snowflake.return_value = expected_requests

        result = get_deletion_requests_from_snowflake(
            deletion_requests_table_info=deletion_request_table,
            retry_errors=True,
            retry_completed=False,
        )

        assert result == expected_requests


def test_execute_target_deletion_success(mocker):
    deletion_request = DeletionRequest(
        id="test-request-id",
        tags={"email": "user@example.com", "user_id": "123"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_target = DeletionTarget(
        system_name="test-target",
        database="test_db",
        schema="test_schema",
        table="test_table",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
        ],
    )

    mock_cursor = MagicMock()
    mock_cursor.rowcount = 2

    mocker.patch(
        "python.data_retention.redact_pii.execute_deletion_query", return_value=mock_cursor
    )

    result = execute_target_deletion(
        deletion_request=deletion_request, deletion_target=deletion_target
    )

    assert result.status == TargetDeletionResultStatus.SUCCESS
    assert result.rows_affected == 2
    assert result.error is None


def test_execute_target_deletion_missing_key_tags(mocker):
    deletion_request = DeletionRequest(
        id="test-request-id",
        tags={"user_id": "123"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_target = DeletionTarget(
        system_name="test-target",
        database="test_db",
        schema="test_schema",
        table="test_table",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
        ],
    )

    result = execute_target_deletion(
        deletion_request=deletion_request, deletion_target=deletion_target
    )

    assert result.status == TargetDeletionResultStatus.ERROR
    assert "Missing key tags" in result.error
    assert result.rows_affected is None


def test_execute_target_deletion_snowflake_error(mocker):
    deletion_request = DeletionRequest(
        id="test-request-id",
        tags={"email": "user@example.com", "user_id": "123"},
        request_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
        status="requested",
        status_dt_utc=datetime.datetime(2025, 4, 1, 12, 0, 0),
    )

    deletion_target = DeletionTarget(
        system_name="test-target",
        database="test_db",
        schema="test_schema",
        table="test_table",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
        ],
    )

    mocker.patch(
        "python.data_retention.redact_pii.execute_deletion_query",
        side_effect=SnowflakeError("Failed to execute query"),
    )

    result = execute_target_deletion(
        deletion_request=deletion_request, deletion_target=deletion_target
    )

    assert result.status == TargetDeletionResultStatus.ERROR
    assert "Failed to execute query" in result.error
    assert result.rows_affected is None
