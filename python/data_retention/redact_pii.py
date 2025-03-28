import click
import os
import yaml
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Dict, List
import json
from python.data_retention.models import DeletionTarget, PiiColumn, DeletionRequestStatus, SnowflakeTable, DeletionRequest, DeletionExecutionResult
from python.data_retention.errors import MissingKeyPiiTags

CONFIG_DIR = Path(__file__).parent / "configs"
REDACTION_TARGETS_DIR = CONFIG_DIR / "targets"
SOURCE_YAML = CONFIG_DIR / "source.yaml"

# Through this code, we refer to redacting PII as "deletion" but we are not actually deleting data, just redacting it.
# The optional options `retry_errors` and `retry_completed` are designed to be triggered by the Airflow env var injection mechanism.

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
    deletion_targets = get_deletion_targets(environment=environment)
    deletion_requests = get_deletion_requests_from_snowflake(environment=environment, retry_errors=retry_errors, retry_completed=retry_completed)
    execute_deletion_requests(deletion_requests, deletion_targets)

def execute_deletion_requests(deletion_requests: List[DeletionRequest], deletion_targets: List[DeletionTarget]) -> DeletionExecutionResult:
    deletion_results = []
    for deletion_request in deletion_requests:        
        for deletion_target in deletion_targets:
            if deletion_target.key_columns not in deletion_request.tags.keys():
                raise MissingKeyPiiTags(
                    f"Missing key columns in deletion request tags:\n"
                    f"Request ID: {deletion_request.request_id}\n"
                    f"Request Tags: {deletion_request.tags}\n"
                    f"Target: {deletion_target.target_name}\n"
                    f"Target Key Columns: {deletion_target.key_columns}"
                    )
            deletion_query = get_deletion_execution_query(deletion_request, deletion_target)
            

def get_deletion_execution_query(deletion_request: DeletionRequest, deletion_target: DeletionTarget) -> str:
    # The comprehension below may need some fuzzy matching for scenarioes like 'email'/'e-mail'
    key_columns = {key: deletion_request.tags[key] for key in deletion_target.key_columns}   
    query = (
        f"UPDATE {deletion_target.table_fqn()}\n"
        f"SET {','.join([f'{column.column_name} = {column.redacted_value}' for column in deletion_target.pii_columns])}\n"
        f"WHERE {','.join([f'{key} = {value}' for key, value in key_columns.items()])}"
    )

    return query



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


def get_deletion_requests_from_snowflake(
    environment: str, retry_errors: bool, retry_completed: bool
) -> List[DeletionRequest]:
    requests_statuses = [DeletionRequestStatus.REQUESTED]
    if retry_errors:
        requests_statuses.append(DeletionRequestStatus.ERROR)
    if retry_completed:
        requests_statuses.append(DeletionRequestStatus.COMPLETED)
    
    deletion_requests_table_info = _get_source_table_info(environment, "deletion_requests")
    query = get_deletion_requests_query(deletion_requests_table_info, requests_statuses)
    sonder_snowflake = _get_sonder_snowflake()
    query_results = sonder_snowflake.ret_query(sql=query)
    deletion_requests = parse_deletion_requests_query(query_results)
    
    requests_nums = {
        "new" : len(request for request in deletion_requests if request.status == DeletionRequestStatus.REQUESTED),
        "error" : len(request for request in deletion_requests if request.status == DeletionRequestStatus.ERROR),
        "completed" : len(request for request in deletion_requests if request.status == DeletionRequestStatus.COMPLETED),
    }
    
    logger.info(
        f"Found {len(deletion_requests)} deletion requests in {environment} environment "
        f"{requests_nums}"
        )
    
    return deletion_requests

def parse_deletion_requests_query(query_results: List[Dict]) -> List[DeletionRequest]:
    return [
        DeletionRequest(
            request_id=row["request_id"],
            tags=row["tags"],
            request_dt_utc=row["request_dt_utc"],
            status=row["status"],
            status_dt_utc=row["status_dt_utc"],
        )
        for row in query_results
    ]

def parse_json_tags(tags: str) -> Dict[str]:
    return json.loads(tags)

def generate_deletion_request_query(deletion_request_table_info: SnowflakeTable, request_statuses: List[DeletionRequestStatus]) -> str:
    return (
        f"SELECT {','.join(deletion_request_table_info.columns)}\n"
        f"FROM {deletion_request_table_info.get_table_fqn()}\n"
        f"WHERE status IN ({','.join([status.value for status in request_statuses])}"
    )

def get_deletion_requests_query(database: str, schema)


def get_deletion_targets(environment: str) -> List[DeletionTarget]:
    targets = []
    for target_system in REDACTION_TARGETS_DIR.glob("*.yaml"):
        target_system_dict = yaml.safe_load(target_system.read_text())
        system_name = target_system_dict["system_name"]
        environment_targets = target_system_dict[environment]
        database = environment_targets["database"]
        schema = environment_targets["schema"]
        for table in environment_targets["tables"]:
            target = DeletionTarget(
                system_name=system_name,
                database=database,
                schema=schema,
                table=table["table_name"],
                key_columns=table["key_columns"],
                pii_columns=[
                    PiiColumn(column_name=column["column_name"], data_type=column["data_type"])
                    for column in table["pii_columns"]
                ],
            )
            targets.append(target)
    logger.info(f"Found {len(targets)} deletion targets in {environment} environment")
    return targets


def _get_source_table_info(environment: str, table_key: str) -> SnowflakeTable:
    source_config = _get_source_config()
    return SnowflakeTable(
        database=source_config["database"][environment],
        schema=source_config["schema"],
        table_name=source_config["tables"][table_key]["table_name"],
        columns=source_config["tables"][table_key]["columns"],
    )
