import click
import os
import yaml
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from snowflake.connector.cursor import SnowflakeCursor
from typing import Dict, List

from python.data_retention.errors import MissingKeyPiiTags, SnowflakeError
from python.data_retention.models import (
    DeletionRequest,
    DeletionRequestStatus,
    DeletionTarget,
    SnowflakeTable,
    TargetDeletion,
    TargetDeletionResultStatus,
)

CONFIG_DIR = Path(__file__).parent / "configs"
DELETION_TARGETS_DIR = CONFIG_DIR / "targets"
SOURCE_YAML = CONFIG_DIR / "source.yaml"

# Throughout this code, we refer to redacting PII as "deletion" but we are not actually
# deleting data, just redacting it.
# The optional options `retry_errors` and `retry_completed` are designed to be triggered
# by the Airflow env var injection mechanism.


@click.option(
    "--environment",
    required=True,
    type=click.Choice(["development", "staging", "production"]),
    help="Environment to redact data from",
)
@click.option(
    "--retry-errors",
    is_flag=True,
    default=os.getenv("RETRY_ERRORS", "False").lower() in ("true", "1", "t"),
    help="Retry requests that fail",
)
@click.option(
    "--retry-completed",
    is_flag=True,
    default=os.getenv("RETRY_COMPLETED", "False").lower() in ("true", "1", "t"),
    help="Retry requests that have already been completed",
)
@click.command()
def delete_pii(environment: str, retry_errors: bool, retry_completed: bool) -> None:
    logger.info(f"PII deletion running with the following scope variables: {locals()}")
    deletion_targets = DeletionTarget.from_targets_dir(
        deletion_targets_dir=DELETION_TARGETS_DIR, environment=environment
    )
    logger.info(f"Found {len(deletion_targets)} deletion targets in {environment} environment")

    deletion_request_table_info = _get_source_table_info(environment, "deletion_requests")
    deletion_result_table_info = _get_source_table_info(environment, "deletion_results")
    logger.info("Loaded deletion_requests and deletion_results table info.")

    deletion_requests = get_deletion_requests_from_snowflake(
        deletion_requests_table_info=deletion_request_table_info,
        retry_errors=retry_errors,
        retry_completed=retry_completed,
    )
    logger.info(
        f"deletion_request types: {type(deletion_requests[0].tags), deletion_requests[0].tags}"
    )
    logger.info(f"Found {len(deletion_requests)} deletion requests in {environment} environment")
    execute_deletion_requests(
        deletion_requests,
        deletion_targets,
        deletion_request_table_info,
        deletion_result_table_info,
    )


def get_deletion_requests_from_snowflake(
    deletion_requests_table_info: SnowflakeTable, retry_errors: bool, retry_completed: bool
) -> List[DeletionRequest]:
    requests_statuses = [DeletionRequestStatus.REQUESTED]
    if retry_errors:
        requests_statuses.append(DeletionRequestStatus.ERROR)
    if retry_completed:
        requests_statuses.append(DeletionRequestStatus.COMPLETED)
    sonder_snowflake = _get_sonder_snowflake()

    deletion_requests = DeletionRequest.requests_from_snowflake(
        DeletionRequest,
        sonder_snowflake=sonder_snowflake,
        deletion_requests_table_info=deletion_requests_table_info,
        request_statuses=requests_statuses,
    )

    requests_nums = {
        "new": len(
            [
                request
                for request in deletion_requests
                if request.status == DeletionRequestStatus.REQUESTED.value
            ]
        ),
        "error": len(
            [
                request
                for request in deletion_requests
                if request.status == DeletionRequestStatus.ERROR.value
            ]
        ),
        "completed": len(
            [
                request
                for request in deletion_requests
                if request.status == DeletionRequestStatus.COMPLETED.value
            ]
        ),
    }

    logger.info(f"Found {len(deletion_requests)} deletion requests: " f"{requests_nums}")

    return deletion_requests


def execute_deletion_requests(
    deletion_requests: List[DeletionRequest],
    deletion_targets: List[DeletionTarget],
    deletion_request_table_info: SnowflakeTable,
    deletion_result_table_info: SnowflakeTable,
) -> None:
    for deletion_request in deletion_requests:
        target_deletions: List[TargetDeletion] = []
        for deletion_target in deletion_targets:
            target_deletion = execute_target_deletion(
                deletion_request=deletion_request, deletion_target=deletion_target
            )
            logger.info(f"Target deletion executed: {target_deletion}")
            target_deletions.append(target_deletion)
            logger.info(
                f"Logging deletion to Snowflake for request {deletion_request.id} "
                f"and target {deletion_target.table_fqn}"
            )
            target_deletion.log_deletion_into_snowflake(
                sonder_snowflake=_get_sonder_snowflake(),
                deletion_results_table_info=deletion_result_table_info,
            )

        deletion_request_final_status = _get_deletion_request_final_status(
            target_deletions, deletion_request
        )
        logger.info(
            f"Updating deletion_request {deletion_request.id} status "
            f"to {deletion_request_final_status.value}."
        )
        deletion_request.update_status_to_snowflake(
            sonder_snowflake=_get_sonder_snowflake(),
            status=deletion_request_final_status.value,
            deletion_request_table_info=deletion_request_table_info,
        )


def execute_target_deletion(
    deletion_request: DeletionRequest, deletion_target: DeletionTarget
) -> TargetDeletion:
    target_deletion = TargetDeletion(
        deletion_request=deletion_request,
        target=deletion_target,
    )
    try:
        target_deletion.validate_key_columns()
    except MissingKeyPiiTags as e:
        target_deletion.status = TargetDeletionResultStatus.ERROR
        target_deletion.error = str(e)
        return target_deletion
    try:
        execution_result = execute_deletion_query(target_deletion.sql)
        target_deletion.rows_affected = execution_result.rowcount
        target_deletion.status = TargetDeletionResultStatus.SUCCESS
    except SnowflakeError as e:
        target_deletion.status = TargetDeletionResultStatus.ERROR
        target_deletion.error = str(e)

    return target_deletion


def execute_deletion_query(query: str) -> SnowflakeCursor:
    sonder_snowflake = _get_sonder_snowflake()
    try:
        query_result = sonder_snowflake.execute(query)
    except Exception as e:
        logger.error(f"Error executing deletion query: {e}")
        raise e
    return query_result


def _get_deletion_request_final_status(target_deletions, deletion_request) -> DeletionRequestStatus:
    all_successful = all(
        [result.status == TargetDeletionResultStatus.SUCCESS for result in target_deletions]
    )
    if all_successful:
        logger.info(f"All target deletions successful for request {deletion_request.id}.")
        deletion_request_status = DeletionRequestStatus.COMPLETED
    else:
        logger.warning(f"Some target deletions failed for request {deletion_request.id}.")
        deletion_request_status = DeletionRequestStatus.ERROR

    return deletion_request_status.value


def _get_source_config() -> Dict:
    request_source = yaml.safe_load(SOURCE_YAML.read_text())
    return request_source


def _get_sonder_snowflake() -> SonderSnowflake:
    return SonderSnowflake(
        user=os.environ["AIRFLOW_SNOWFLAKE_ACCTADMIN_USER"],
        password=os.environ["AIRFLOW_SNOWFLAKE_ACCTADMIN_PW"],
        warehouse="data_etl",
        account="yq44389.us-east-1",
        role="ACCOUNTADMIN",
    )


def _get_source_table_info(environment: str, table_key: str) -> SnowflakeTable:
    source_config = _get_source_config()
    return SnowflakeTable(
        database=source_config["database"][environment],
        schema=source_config["schema"],
        table_name=source_config["tables"][table_key]["table_name"],
        columns=source_config["tables"][table_key]["columns"],
    )
