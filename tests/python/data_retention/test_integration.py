import os
import pytest
import traceback
from click.testing import CliRunner
from dengbase.logger import logger
from pii_integration_base import CONFIG_DIR, TARGETS_DIR, PiiIntegrationBase
from unittest.mock import patch

import python.data_retention.redact_pii as redact_pii_module
from python.data_retention.models import DeletionRequestStatus
from python.data_retention.redact_pii import delete_pii


@pytest.fixture(scope="session")
def check_env_variables():
    required_vars = ["TEST_EMAIL", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD", "SNOWFLAKE_ROLE"]

    missing_vars = [var for var in required_vars if var not in os.environ]
    if missing_vars:
        pytest.fail(
            f"Required environment variables not set: {', '.join(missing_vars)}. "
            f"Please set these variables before running the tests."
        )

    yield


@pytest.fixture(scope="module")
def integration_setup(check_env_variables):
    """Set up and tear down the test environment."""
    base = PiiIntegrationBase()
    base.setup_class()

    test_email = os.getenv("TEST_EMAIL")

    test_resources = {
        "snowflake": base.snowflake,
        "test_email": test_email,
        "insert_data": base._insert_deletion_requests_data,
        "deletion_request": base.query_request_status,
        "deletion_result": base.query_deletion_results,
    }

    yield test_resources

    base.teardown_class()


def test_successful_redaction(integration_setup):
    request_id = integration_setup["insert_data"]({"email": integration_setup["test_email"]})

    runner = CliRunner()

    with patch.object(redact_pii_module, "CONFIG_DIR", CONFIG_DIR), patch.object(
        redact_pii_module, "DELETION_TARGETS_DIR", TARGETS_DIR
    ), patch.object(redact_pii_module, "SOURCE_YAML", CONFIG_DIR / "source.yaml"), patch.object(
        redact_pii_module, "_get_sonder_snowflake", return_value=integration_setup["snowflake"]
    ):

        result = runner.invoke(delete_pii, ["--environment", "development"], catch_exceptions=False)

        logger.info(f"Exit code: {result.exit_code}")
        logger.info(f"Output: {result.output}")
        if hasattr(result, "exception") and result.exception:
            logger.error(f"Exception: {result.exception}")
            traceback.print_exception(
                type(result.exception), result.exception, result.exception.__traceback__
            )

        status = integration_setup["deletion_request"](request_id)
        assert (
            status == DeletionRequestStatus.COMPLETED.value
        ), f"Expected COMPLETED status but got {status}"

        results = integration_setup["deletion_result"](request_id)
        assert len(results) > 0, "No deletion results found"
        for result_row in results:
            assert (
                result_row["STATUS"] == "success"
            ), f"Expected success status but got {result_row['STATUS']}"
            assert result_row["ROW_AFFECTED"] > 0, "Expected rows to be affected"


def test_failed_redaction_missing_keys(integration_setup):
    """Test PII redaction failure due to missing key columns."""
    request_id = integration_setup["insert_data"]({"user_id": "12345", "name": "Test User"})
    runner = CliRunner()

    with patch.object(redact_pii_module, "CONFIG_DIR", CONFIG_DIR), patch.object(
        redact_pii_module, "DELETION_TARGETS_DIR", TARGETS_DIR
    ), patch.object(redact_pii_module, "SOURCE_YAML", CONFIG_DIR / "source.yaml"), patch.object(
        redact_pii_module, "_get_sonder_snowflake", return_value=integration_setup["snowflake"]
    ):
        result = runner.invoke(delete_pii, ["--environment", "development"], catch_exceptions=False)

        logger.info(f"Exit code: {result.exit_code}")
        logger.info(f"Output: {result.output}")

        status = integration_setup["deletion_request"](request_id)
        assert (
            status == DeletionRequestStatus.ERROR.value
        ), f"Expected ERROR status but got {status}"

        results = integration_setup["deletion_result"](request_id)
        assert len(results) > 0, "No deletion results found"

        for result_row in results:
            assert (
                result_row["STATUS"] == "error"
            ), f"Expected error status but got {result_row['STATUS']}"
            assert (
                "Missing key tags" in result_row["ERRORS"]
            ), "Expected 'Missing key tags' in error message"
            assert result_row["ROW_AFFECTED"] == 0, "Expected no rows to be affected"
