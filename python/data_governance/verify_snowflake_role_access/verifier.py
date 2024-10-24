from dengbase import sonder_snowflake
from snowflake.connector import ProgrammingError as SnowflakeProgrammingError

from python.data_governance.verify_snowflake_role_access.models import (
    OperationEnum,
    ResultEnum,
    Rule,
    RuleTypeEnum,
    VerificationResult,
)


class VerificationError(Exception):
    pass


class RuleVerifier:
    def __init__(self, snowflake: sonder_snowflake.SonderSnowflake):
        self._snowflake = snowflake

    def verify(self, rule: Rule) -> VerificationResult:
        try:
            self._set_role(rule)
            result = self._verify_rule(rule)
        except Exception as exc:  # noqa: E722
            return VerificationResult(ResultEnum.error, message=f"An error occurred: {str(exc)}")
        return VerificationResult(result)

    def _set_role(self, rule: Rule) -> None:
        try:
            self._snowflake.execute("USE ROLE IDENTIFIER(%s)", sql_params=(rule.role,))
        except SnowflakeProgrammingError:
            raise VerificationError(f"Could not assume role '{rule.role}'")

    def _verify_rule(self, rule: Rule) -> ResultEnum:
        if rule.operation == OperationEnum.select:
            return self._verify_select_rule(rule)

    def _verify_select_rule(self, rule: Rule) -> ResultEnum:
        try:
            self._snowflake.execute(
                "SELECT * FROM IDENTIFIER(%s) LIMIT 0", sql_params=(rule.resource,)
            )
        except SnowflakeProgrammingError:
            # Role wasn't able to SELECT resource
            if rule.type == RuleTypeEnum.allow:
                # Role was supposed to be able to SELECT resource!
                return ResultEnum.failure
        else:
            # Role could SELECT resource
            if rule.type == RuleTypeEnum.deny:
                # Role was not supposed to be able to SELECT resource!
                return ResultEnum.failure

        return ResultEnum.success
