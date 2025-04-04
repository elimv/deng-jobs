import pytest
import yaml
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from python.data_retention.models import (
    DeletionRequest,
    DeletionTarget,
    PiiColumn,
    SnowflakeTable,
    TargetDeletion,
    TargetDeletionResultStatus,
)


@pytest.fixture
def deletion_requests_valid_keys_objects() -> List[DeletionRequest]:
    return [
        DeletionRequest(
            request_id="request-1",
            tags={
                "email": "user1@example.com",
                "last_name": "Fake Last Name",
                "phone_number": "123-456-7890",
            },
            request_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
            status="requested",
            status_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
        ),
        DeletionRequest(
            request_id="request-2",
            tags={
                "email": "user2@example.com",
                "name": "Fake User Name",
                "last_name": "Fake Last Name",
                "phone_number": "123-456-7890",
            },
            request_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
            status="error",
            status_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
        ),
        DeletionRequest(
            request_id="request-3",
            tags={
                "email": "user3@example.com",
                "last_name": "Fake Last Name",
                "phone_number": "123-456-7890",
            },
            request_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
            status="completed",
            status_dt_utc=datetime(2025, 3, 17, 0, 0, 0),
        ),
    ]


@pytest.fixture
def deletion_requests_missing_keys_objects() -> List[DeletionRequest]:
    return [
        DeletionRequest(
            request_id="missing-keys-1",
            tags={"email": "user3@example.com", "account_id": "456"},
            request_dt_utc=datetime(2025, 3, 15, 0, 0, 0),
            status="requested",
            status_dt_utc=datetime(2025, 3, 15, 0, 0, 0),
        ),
        DeletionRequest(
            request_id="missing-keys-2",
            tags={"phone": "555-1234", "customer_id": "789"},
            request_dt_utc=datetime(2025, 3, 16, 0, 0, 0),
            status="requested",
            status_dt_utc=datetime(2025, 3, 16, 0, 0, 0),
        ),
    ]


@pytest.fixture
def deletion_target() -> DeletionTarget:
    return DeletionTarget(
        system_name="test",
        database="database_test",
        schema="schema_test",
        table="test",
        key_columns=["email"],
        pii_columns=[
            PiiColumn(name="email", data_type="string"),
            PiiColumn(name="name", data_type="string"),
            PiiColumn(name="last_name", data_type="string"),
        ],
    )


@pytest.fixture
def deletion_targets_dir(tmp_path) -> Path:
    """Create a temporary directory with target YAML files matching expected_deletion_targets."""
    targets_dir = tmp_path / "targets"
    targets_dir.mkdir()

    target_a_yaml = targets_dir / "test_target_a_and_d.yaml"
    target_a_yaml.write_text(
        """
system_name: test_target_a_and_d
production:
  database: test_target_a_db
  schema: test_target_schema
  tables:
    - table_name: test_target_table
      key_columns:
        - email
        - last_name
      pii_columns:
        - column_name: email
          data_type: string
        - column_name: name
          data_type: string
        - column_name: last_name
          data_type: string
development:
  database: test_target_d_db
  schema: test_target_schema
  tables:
    - table_name: test_target_table
      key_columns:
        - email
        - last_name
      pii_columns:
        - column_name: email
          data_type: string
        - column_name: name
          data_type: string
        - column_name: last_name
          data_type: string
"""
    )

    target_bc_yaml = targets_dir / "test_target_b_and_c.yaml"
    target_bc_yaml.write_text(
        """
system_name: test_target_b_and_c
production:
  database: test_target_b_db
  schema: test_target_schema
  tables:
    - table_name: test_target_table
      key_columns:
        - email
        - phone_number
      pii_columns:
        - column_name: email
          data_type: string
        - column_name: phone_number
          data_type: string
development:
  database: test_target_c_db
  schema: test_target_schema
  tables:
    - table_name: test_target_table
      key_columns:
        - email
        - phone_number
      pii_columns:
        - column_name: email
          data_type: string
        - column_name: name
          data_type: string
"""
    )

    return targets_dir


@pytest.fixture
def expected_targets_dict() -> Dict[str, List[DeletionTarget]]:
    return {
        "production": [
            DeletionTarget(
                system_name="test_target_a_and_d",
                database="test_target_a_db",
                schema="test_target_schema",
                table="test_target_table",
                key_columns=["email", "last_name"],
                pii_columns=[
                    PiiColumn(name="email", data_type="string"),
                    PiiColumn(name="name", data_type="string"),
                    PiiColumn(name="last_name", data_type="string"),
                ],
            ),
            DeletionTarget(
                system_name="test_target_b_and_c",
                database="test_target_b_db",
                schema="test_target_schema",
                table="test_target_table",
                key_columns=["email", "phone_number"],
                pii_columns=[
                    PiiColumn(name="email", data_type="string"),
                    PiiColumn(name="phone_number", data_type="string"),
                ],
            ),
        ],
        "development": [
            DeletionTarget(
                system_name="test_target_a_and_d",
                database="test_target_d_db",
                schema="test_target_schema",
                table="test_target_table",
                key_columns=["email", "last_name"],
                pii_columns=[
                    PiiColumn(name="email", data_type="string"),
                    PiiColumn(name="name", data_type="string"),
                    PiiColumn(name="last_name", data_type="string"),
                ],
            ),
            DeletionTarget(
                system_name="test_target_b_and_c",
                database="test_target_c_db",
                schema="test_target_schema",
                table="test_target_table",
                key_columns=["email", "phone_number"],
                pii_columns=[
                    PiiColumn(name="email", data_type="string"),
                    PiiColumn(name="name", data_type="string"),
                ],
            ),
        ],
    }


@pytest.fixture
def source_yaml_file(tmp_path) -> Path:
    source_file = tmp_path / "source.yaml"
    source_content = {
        "database": {
            "development": "DATA_PLATFORM_DEVELOPMENT",
            "staging": "DATA_PLATFORM_STAGING",
            "production": "DATA_PLATFORM_PRODUCTION",
        },
        "schema": "pii",
        "tables": {
            "deletion_requests": {
                "table_name": "deletion_requests",
                "columns": ["request_id", "tags", "request_dt_utc", "status", "status_dt_utc"],
            },
            "deletion_results": {
                "table_name": "deletion_results",
                "columns": [
                    "id",
                    "request_id",
                    "table_name",
                    "key_column",
                    "key_value",
                    "created_at_utc",
                    "status",
                    "status_dt_utc",
                ],
            },
        },
    }
    source_file.write_text(yaml.dump(source_content))
    return source_file


@pytest.fixture
def source_config(source_yaml_file) -> Dict:
    return yaml.safe_load(source_yaml_file.read_text())


@pytest.fixture
def mock_config_paths(monkeypatch, deletion_targets_dir, source_yaml_file):
    monkeypatch.setattr(
        "python.data_retention.redact_pii.DELETION_TARGETS_DIR", deletion_targets_dir
    )
    monkeypatch.setattr("python.data_retention.redact_pii.SOURCE_YAML", source_yaml_file)
