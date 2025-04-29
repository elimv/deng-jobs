import pytest

from python.data_retention.errors import MissingKeyPiiTags
from python.data_retention.models import (
    DeletionTarget,
    PiiColumn,
    SnowflakeTable,
    TargetDeletion,
    TargetDeletionResultStatus,
)


def test_snowflake_table_fqn():
    table = SnowflakeTable(
        database="db",
        schema="schema",
        table_name="table",
        columns=["col1", "col2"],
    )
    assert table.get_table_fqn() == "db.schema.table"


@pytest.mark.parametrize(
    "name,data_type,expected_value",
    [
        ("email", "string", "redacted@example.com"),
        ("phone", "string", "000-000-0000"),
        ("address", "string", "1 Redacted Street, Redacted City, CA 90210, US"),
        ("created_at", "timestamp", "1970-01-01 00:00:00"),
        ("birth_date", "date", "1970-01-01"),
        ("other_field", "string", "REDACTED"),
    ],
)
def test_pii_column_redacted_value(name, data_type, expected_value):
    column = PiiColumn(name=name, data_type=data_type)
    assert column.redacted_value == expected_value


def test_deletion_target_table_fqn(deletion_target):
    assert deletion_target.table_fqn == "database_test.schema_test.test"


@pytest.mark.parametrize("environment", ["production", "development"])
def test_deletion_target_from_targets_dir(deletion_targets_dir, expected_targets_dict, environment):
    expected_targets = expected_targets_dict[environment]

    targets = DeletionTarget.from_targets_dir(
        deletion_targets_dir=deletion_targets_dir, environment=environment
    )

    assert len(targets) == len(expected_targets)
    for target in targets:
        assert target in expected_targets


@pytest.mark.parametrize("environment", ["production", "development"])
def test_target_deletion_validate_key_columns_success(
    deletion_requests_valid_keys_objects, expected_targets_dict, environment
):
    targets = expected_targets_dict[environment]

    for target in targets:
        for request in deletion_requests_valid_keys_objects:
            target_deletion = TargetDeletion(deletion_request=request, target=target)

            target_deletion.validate_key_columns()


@pytest.mark.parametrize("environment", ["production", "development"])
def test_target_deletion_validate_key_columns_missing_keys(
    deletion_requests_missing_keys_objects, expected_targets_dict, environment
):
    targets = expected_targets_dict[environment]

    for target in targets:
        for request in deletion_requests_missing_keys_objects:
            target_deletion = TargetDeletion(
                deletion_request=request,
                target=target,
                rows_affected=None,
                status=TargetDeletionResultStatus.PENDING,
                error=None,
            )

            with pytest.raises(MissingKeyPiiTags):
                target_deletion.validate_key_columns()


@pytest.mark.parametrize("environment", ["production", "development"])
def test_target_deletion_sql_generation(
    deletion_requests_valid_keys_objects, expected_targets_dict, environment
):
    requests = deletion_requests_valid_keys_objects
    targets = expected_targets_dict[environment]
    for target in targets:
        for request in requests:
            target_deletion = TargetDeletion(
                deletion_request=request,
                target=target,
                rows_affected=None,
                status=TargetDeletionResultStatus.PENDING,
                error=None,
            )

            key_columns = {
                key: target_deletion.deletion_request.tags[key]
                for key in target_deletion.target.key_columns
            }
            key_values = [f"{key} = '{value}'" for key, value in key_columns.items()]
            where_clause = " AND ".join(key_values)
            pii_values = [
                f"{column.name} = '{column.redacted_value}'"
                for column in target_deletion.target.pii_columns
            ]
            set_clause = ",".join(pii_values)

            expected_sql = (
                f"UPDATE {target_deletion.target.table_fqn}\n"
                f"SET {set_clause}\n"
                f"WHERE {where_clause};"
            )

            assert target_deletion.sql == expected_sql
