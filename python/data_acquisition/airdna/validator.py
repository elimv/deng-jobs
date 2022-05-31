import abc
import enum
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Dict, List, Optional


class ValidationOutcome(enum.Enum):
    SUCCESS = "success"
    ERROR = "error"


class ValidationResult(abc.ABC):
    def __init__(
        self,
        outcome: ValidationOutcome,
        message_lines: Optional[List[str]] = None,
    ):
        self._outcome = outcome
        if message_lines is None:
            self._message_lines = []
        else:
            self._message_lines = message_lines

    @property
    def outcome(self) -> ValidationOutcome:
        return self._outcome

    def __str__(self) -> str:
        return "\n".join(self._message_lines)


class DataValidation:
    def __init__(self, snowflake: SonderSnowflake, configuration: List[Dict], database_name: str):
        self.snowflake = snowflake
        self._configuration = configuration
        self.database_name = database_name

    def get_count(self, sql: str, count_column="CNT") -> int:
        result = self.snowflake.query_to_df(sql)
        return result.loc[0, count_column]

    def validate(self) -> List[ValidationResult]:
        validate_results = []
        for validate_rule in self._configuration:
            cnt = self.get_count(validate_rule["sql"].format(database_name=self.database_name))
            if cnt != validate_rule["expected"]:
                validate_results.append(
                    ValidationResult(
                        outcome=ValidationOutcome.ERROR,
                        message_lines=[
                            f"'{validate_rule['name']}' failed: "
                            f"expected value {validate_rule['expected']} but get {cnt}"
                        ],
                    )
                )
            else:
                validate_results.append(ValidationResult(outcome=ValidationOutcome.SUCCESS))
        return validate_results
