from enum import Enum
from pydantic import BaseModel


class ResultEnum(str, Enum):
    success = "success"
    failure = "failure"
    error = "error"


class VerificationResult:
    def __init__(self, result: ResultEnum):
        self._result = result

    def __str__(self) -> str:
        return self.outcome

    def is_success(self) -> bool:
        return self._result == ResultEnum.success

    @property
    def outcome(self) -> str:
        return self._result.name


class RuleTypeEnum(str, Enum):
    allow = "allow"
    deny = "deny"


class OperationEnum(str, Enum):
    select = "select"


class Rule(BaseModel):
    type: RuleTypeEnum
    role: str
    resource: str
    operation: OperationEnum
    reason: str
