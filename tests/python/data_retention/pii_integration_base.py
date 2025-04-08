import json
import os
import uuid
import yaml
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, ClassVar, Dict, Optional

# Constants
TEST_DATABASE = "data_platform_testing"
PII_SCHEMA = "pii"
PII_REDACT_TESTING = "pii_redact_testing"
TEST_TARGET_FILE = "test_target.yaml"
TABLES_TO_CLONE = [
    ("prod_repl", "iterable", "EVENT"),
    ("prod_repl", "iterable", "USER_HISTORY"),
]
CONFIG_DIR = Path(__file__).parent / "configs"
TARGETS_DIR = CONFIG_DIR / "targets"


class PiiIntegrationBase:
    """Base class for PII redaction integration tests."""

    # Class variables
    snowflake: ClassVar[SonderSnowflake] = None

    @classmethod
    def setup_class(cls):
        cls.snowflake = SonderSnowflake(
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            warehouse="data_etl",
            account="yq44389.us-east-1",
            role=os.environ["SNOWFLAKE_ROLE"],
        )

        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        TARGETS_DIR.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created directories: {CONFIG_DIR} and {TARGETS_DIR}")

        cls._create_helper_objects()
        cls._clone_tables()
        cls._create_test_target_config()
        cls._create_source_config()

    @classmethod
    def teardown_class(cls):
        """Clean up after all tests."""
        try:
            cls.snowflake.execute(f"DROP SCHEMA IF EXISTS {TEST_DATABASE}.{PII_REDACT_TESTING}")
            logger.info(f"Successfully dropped schema {TEST_DATABASE}.{PII_REDACT_TESTING}")

            cls.snowflake.execute(f"DROP SCHEMA IF EXISTS {TEST_DATABASE}.{PII_SCHEMA}")
            logger.info(f"Successfully dropped schema {TEST_DATABASE}.{PII_SCHEMA}")

            cls.snowflake.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE}")
            logger.info(f"Successfully dropped database {TEST_DATABASE}")

            cls._clean_config_files()

        except Exception as e:
            logger.error(f"Error during teardown: {e}")

    @classmethod
    def _clean_config_files(cls):
        target_config_path = TARGETS_DIR / TEST_TARGET_FILE
        if target_config_path.exists():
            target_config_path.unlink()
            logger.info(f"Deleted test target config: {target_config_path}")

        source_config_path = CONFIG_DIR / "source.yaml"
        if source_config_path.exists():
            source_config_path.unlink()
            logger.info(f"Deleted source config: {source_config_path}")

        try:
            if TARGETS_DIR.exists() and not any(TARGETS_DIR.iterdir()):
                TARGETS_DIR.rmdir()
                logger.info(f"Removed targets directory: {TARGETS_DIR}")

            if CONFIG_DIR.exists() and not any(CONFIG_DIR.iterdir()):
                CONFIG_DIR.rmdir()
                logger.info(f"Removed config directory: {CONFIG_DIR}")
        except Exception as e:
            logger.warning(f"Could not remove directories: {e}")

    @classmethod
    def _create_helper_objects(cls) -> None:
        cls.snowflake.execute(f"CREATE DATABASE IF NOT EXISTS {TEST_DATABASE}")
        logger.info(f"Successfully created database {TEST_DATABASE}")
        cls.snowflake.execute(f"CREATE SCHEMA IF NOT EXISTS {TEST_DATABASE}.{PII_REDACT_TESTING}")
        logger.info(f"Successfully created schema {TEST_DATABASE}.{PII_REDACT_TESTING}")
        cls.snowflake.execute(f"CREATE SCHEMA IF NOT EXISTS {TEST_DATABASE}.{PII_SCHEMA}")
        logger.info(f"Successfully created schema {TEST_DATABASE}.{PII_SCHEMA}")

        cls.snowflake.execute(
            f"CREATE OR REPLACE TABLE {TEST_DATABASE}.{PII_SCHEMA}.deletion_requests ("
            f"id VARCHAR(36) NOT NULL,"
            f"tags OBJECT NOT NULL,"
            f"created_at_utc TIMESTAMP_NTZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),"
            f"status VARCHAR NOT NULL DEFAULT 'requested',"
            f"status_dt_utc TIMESTAMP_NTZ NOT NULL DEFAULT CURRENT_TIMESTAMP());"
        )
        logger.info(f"Successfully CREATED table {TEST_DATABASE}.{PII_SCHEMA}.deletion_requests")

        cls.snowflake.execute(
            f"CREATE OR REPLACE TABLE {TEST_DATABASE}.{PII_SCHEMA}.deletion_results ("
            f"id VARCHAR(36) NOT NULL DEFAULT UUID_STRING(),"
            f"request_id VARCHAR(36) NOT NULL,"
            f"table_name VARCHAR NOT NULL,"
            f"key_columns ARRAY NOT NULL,"
            f"pii_columns ARRAY NOT NULL,"
            f"row_affected INT NOT NULL DEFAULT 0,"
            f"status VARCHAR NOT NULL,"
            f"errors VARCHAR,"
            f"created_at_utc TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP());"
        )
        logger.info(f"Successfully CREATED table {TEST_DATABASE}.{PII_SCHEMA}.deletion_results")

    @classmethod
    def _clone_tables(cls):
        """Clone tables from production to testing schema."""
        tables_to_clone = TABLES_TO_CLONE

        for source_db, source_schema, source_table in tables_to_clone:
            sql = (
                f"CREATE TABLE IF NOT EXISTS {TEST_DATABASE}.{PII_REDACT_TESTING}.{source_table} "
                f"CLONE {source_db}.{source_schema}.{source_table}"
            )
            cls.snowflake.execute(sql)
            logger.info(
                f"Successfully cloned {source_db}.{source_schema}.{source_table} into "
                f"{TEST_DATABASE}.{PII_REDACT_TESTING}.{source_table}"
            )

    @classmethod
    def _create_source_config(cls):
        source_config_path = CONFIG_DIR / "source.yaml"

        source_config = {
            "database": {"development": TEST_DATABASE},
            "schema": PII_SCHEMA,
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
        logger.info(f"Created source config at: {source_config_path}")

    @classmethod
    def _create_test_target_config(cls):
        target_config_path = TARGETS_DIR / TEST_TARGET_FILE

        test_config = {
            "system_name": "test",
            "development": {
                "database": TEST_DATABASE,
                "schema": PII_REDACT_TESTING,
                "tables": [
                    {
                        "table_name": "USER_HISTORY",
                        "key_columns": ["email"],
                        "pii_columns": [
                            {"column_name": "email", "data_type": "string"},
                            {"column_name": "first_name", "data_type": "string"},
                            {"column_name": "last_name", "data_type": "string"},
                            {"column_name": "phone_number", "data_type": "string"},
                        ],
                    },
                    {
                        "table_name": "EVENT",
                        "key_columns": ["email"],
                        "pii_columns": [{"column_name": "email", "data_type": "string"}],
                    },
                ],
            },
        }

        with open(target_config_path, "w") as f:
            yaml.dump(test_config, f)
        logger.info(f"Created test target config at: {target_config_path}")

    @classmethod
    def _insert_deletion_requests_data(cls, tags: Dict[str, Any]) -> str:
        request_id = str(uuid.uuid4())
        tags_json = json.dumps(tags)

        sql = f"""
            INSERT INTO {TEST_DATABASE}.{PII_SCHEMA}.deletion_requests (id, tags, status)
            SELECT
                '{request_id}',
                PARSE_JSON('{tags_json}'),
                'requested'
            """

        cls.snowflake.execute(sql)
        logger.info(f"Inserted deletion request with ID: {request_id}")
        return request_id

    @classmethod
    def query_request_status(cls, request_id: str) -> Optional[str]:
        result = cls.snowflake.ret_query(
            f"""
            SELECT status FROM {TEST_DATABASE}.{PII_SCHEMA}.deletion_requests
            WHERE id = '{request_id}'
            """
        )
        if result and len(result) > 0:
            return result[0]["STATUS"]
        return None

    @classmethod
    def query_deletion_results(cls, request_id: str):
        return cls.snowflake.ret_query(
            f"""
            SELECT * FROM {TEST_DATABASE}.{PII_SCHEMA}.deletion_results
            WHERE request_id = '{request_id}'
            """
        )
