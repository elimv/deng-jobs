from dataclasses import dataclass

import re
from datetime import datetime
from enum import Enum
from typing import Dict, List, Literal


class DeletionRequestStatus(Enum):
    REQUESTED = "requested"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class PiiColumn:
    column_name: str
    data_type: str

    @property
    def redacted_value(self) -> str:
        # if column name is like email
        if re.sub(r"[^a-zA-Z]", "", self.column_name).lower() == "email":
            return "redacted@example.com"
        if re.sub(r"[^a-zA-Z]", "", self.column_name).lower() == "phone":
            return "000-000-0000"
        if "address" in self.column_name.lower():
            return "1 Redacted Street, Redacted City, CA 90210, US"
        if self.data_type.lower() == "timestamp":
            return "1970-01-01 00:00:00"
        if self.data_type.lower() == "date":
            return "1970-01-01"
        return "REDACTED"


@dataclass
class DeletionTarget:
    target_name: str
    database: str
    schema: str
    table: str
    key_columns: List[str]
    pii_columns: List[PiiColumn]

    @property
    def table_fqn(self) -> str:
        return f"{self.database}.{self.schema}.{self.table}"


@dataclass
class DeletionRequest:
    request_id: str
    tags: Dict[str, str]
    request_dt_utc: datetime
    status: Literal["requested", "completed", "error"]
    status_dt_utc: datetime


@dataclass
class DeletionResult:
    request_id: str
    target: str
    columns: List[str]
    rows_affected: int
    errors: str


@dataclass
class DeletionExecutionResult:
    deletion_request: DeletionRequest
    deletion_results: List[DeletionResult]
    request_status: Literal["completed", "error"]


@dataclass
class SnowflakeTable:
    database: str
    schema: str
    table_name: str
    columns: List[str]

    def get_table_fqn(self) -> str:
        return f"{self.database}.{self.schema}.{self.table_name}"
