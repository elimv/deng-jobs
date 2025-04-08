from dataclasses import dataclass

import json
import re
import yaml
from datetime import datetime
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from enum import Enum
from pathlib import Path
from typing import Dict, List, Literal, Optional

from python.data_retention.errors import MissingKeyPiiTags


class DeletionRequestStatus(Enum):
    REQUESTED = "requested"
    COMPLETED = "completed"
    ERROR = "error"


class TargetDeletionResultStatus(Enum):
    SUCCESS = "success"
    PENDING = "pending"
    ERROR = "error"


@dataclass
class SnowflakeTable:
    database: str
    schema: str
    table_name: str
    columns: List[str]

    def get_table_fqn(self) -> str:
        return f"{self.database}.{self.schema}.{self.table_name}"


@dataclass
class PiiColumn:
    name: str
    data_type: str

    @property
    def redacted_value(self) -> str:
        # if column name is like email
        if re.sub(r"[^a-zA-Z]", "", self.name).lower() == "email":
            return "redacted@example.com"
        if re.sub(r"[^a-zA-Z]", "", self.name).lower() == "phone":
            return "000-000-0000"
        if "address" in self.name.lower():
            return "1 Redacted Street, Redacted City, CA 90210, US"
        if self.data_type.lower() == "timestamp":
            return "1970-01-01 00:00:00"
        if self.data_type.lower() == "date":
            return "1970-01-01"
        return "REDACTED"


@dataclass
class DeletionTarget:
    """
    Represents a target for deletion in Snowflake as it is defined in a yaml file
    """

    system_name: str
    database: str
    schema: str
    table: str
    key_columns: List[str]
    pii_columns: List[PiiColumn]

    @property
    def table_fqn(self) -> str:
        return f"{self.database}.{self.schema}.{self.table}"

    @classmethod
    def from_targets_dir(
        cls, deletion_targets_dir: Path, environment: str
    ) -> List["DeletionTarget"]:
        targets = []
        for target_system in deletion_targets_dir.glob("*.yaml"):
            target_system_dict = yaml.safe_load(target_system.read_text())
            logger.info(f"Loading target yaml {target_system_dict}")
            system_name = target_system_dict["system_name"]
            environment_targets = target_system_dict[environment]
            database = environment_targets["database"]
            schema = environment_targets["schema"]
            for table in environment_targets["tables"]:
                target = cls(
                    system_name=system_name,
                    database=database,
                    schema=schema,
                    table=table["table_name"],
                    key_columns=table["key_columns"],
                    pii_columns=[
                        PiiColumn(name=column["column_name"], data_type=column["data_type"])
                        for column in table["pii_columns"]
                    ],
                )
                targets.append(target)
        return targets


@dataclass
class DeletionRequest:
    """
    Represents a deletion request row in the Snowflake table
    """

    id: str
    tags: Dict[str, str]
    request_dt_utc: datetime
    status: Literal["requested", "completed", "error"]
    status_dt_utc: datetime

    def __post_init__(self):
        if isinstance(self.tags, str):
            try:
                self.tags = json.loads(self.tags)
            except json.JSONDecodeError as error:
                logger.error(f"Error parsing JSON tags for request {self.id}: {error}")
                raise ValueError(f"Failed to parse tags as JSON for request {self.id}: {error}")

    def update_status_to_snowflake(
        self,
        sonder_snowflake: SonderSnowflake,
        status: str,
        deletion_request_table_info: SnowflakeTable,
    ) -> None:
        sql = (
            f"UPDATE {deletion_request_table_info.get_table_fqn()}\n"
            f"SET status = '{status}', status_dt_utc = CURRENT_TIMESTAMP()\n"
            f"WHERE id = '{self.id}'"
        )
        sonder_snowflake.execute(sql)

    @staticmethod
    def requests_from_snowflake(
        cls,
        sonder_snowflake: SonderSnowflake,
        deletion_requests_table_info: SnowflakeTable,
        request_statuses: List[DeletionRequestStatus],
    ) -> List["DeletionRequest"]:
        columns_clause = ",".join(deletion_requests_table_info.columns)
        status_values = [f"'{status.value.lower()}'" for status in request_statuses]
        status_in_clause = ",".join(status_values)
        sql = (
            f"SELECT {columns_clause}\n"
            f"FROM {deletion_requests_table_info.get_table_fqn()}\n"
            f"WHERE status IN ({status_in_clause});"  # noqa: E501
        )
        query_result = sonder_snowflake.ret_query(sql)
        deletion_requests = []
        for row in query_result:
            deletion_requests.append(
                cls(
                    id=row["ID"],
                    tags=row["TAGS"],
                    request_dt_utc=row["CREATED_AT_UTC"],
                    status=row["STATUS"],
                    status_dt_utc=row["STATUS_DT_UTC"],
                )
            )
        return deletion_requests


@dataclass
class TargetDeletion:
    """
    Represents the task of deleting a target in Snowflake based on a deletion request
    loosely maps to deletion_result table in Snowflake
    """

    deletion_request: DeletionRequest
    target: DeletionTarget
    rows_affected: Optional[int] = None
    error: Optional[str] = None
    status: TargetDeletionResultStatus = TargetDeletionResultStatus.PENDING

    def validate_key_columns(self):
        missing_tags = []
        for column in self.target.key_columns:
            if column not in self.deletion_request.tags:
                missing_tags.append(column)
        if missing_tags:
            error = (
                f"Missing key tags in deletion request {self.deletion_request.id}: "
                f"{', '.join([tag for tag in missing_tags])}"
            )
            raise MissingKeyPiiTags(error)

    def log_deletion_into_snowflake(
        self,
        sonder_snowflake: SonderSnowflake,
        deletion_results_table_info: SnowflakeTable,
    ) -> None:
        pii_column_names_array = ", ".join(
            [f"'{column.name}'" for column in self.target.pii_columns]
        )
        key_column_names_array = ", ".join(
            [f"'{column_name}'" for column_name in self.target.key_columns]
        )
        error_value = "" if self.error is None else f"{self.error}"
        row_affected = 0 if self.rows_affected is None else self.rows_affected
        status_value = self.status.value

        sql = (
            f"INSERT INTO {deletion_results_table_info.get_table_fqn()}\n"
            f"(request_id, table_name, key_columns, pii_columns, row_affected, status, errors)\n"
            f"SELECT '{self.deletion_request.id}','{self.target.table_fqn}'"
            f",ARRAY_CONSTRUCT({key_column_names_array}),ARRAY_CONSTRUCT({pii_column_names_array}),"
            f"{row_affected},'{status_value}','{error_value}';"
        )
        sonder_snowflake.execute(sql)

    @property
    def sql(self) -> str:
        key_columns = {key: self.deletion_request.tags[key] for key in self.target.key_columns}
        key_values = [f"{key} = '{value}'" for key, value in key_columns.items()]
        where_clause = " AND ".join(key_values)
        pii_values = [
            f"{column.name} = '{column.redacted_value}'" for column in self.target.pii_columns
        ]
        set_clause = ",".join(pii_values)

        query = f"UPDATE {self.target.table_fqn}\n" f"SET {set_clause}\n" f"WHERE {where_clause};"
        return query
