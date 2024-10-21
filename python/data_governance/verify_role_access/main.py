import click
import logging
import os
import sys
import yaml
from collections import Counter
from dengbase import sonder_snowflake
from enum import Enum
from pydantic.v1 import BaseModel
from snowflake.connector import ProgrammingError as SnowflakeProgrammingError
from typing import List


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


def read_rule_file(rule_file_path: str) -> List[Rule]:
    print(f"Reading {rule_file_path}")
    with open(rule_file_path, "r") as ff:
        rule_file_data = yaml.safe_load(ff)

    return [Rule(**data) for data in rule_file_data["rules"]]


class RuleVerifier:
    def __init__(self, snowflake: sonder_snowflake.SonderSnowflake):
        self._snowflake = snowflake

    def verify(self, rule: Rule):
        self._snowflake.execute("USE ROLE IDENTIFIER(%s)", sql_params=(rule.role,))

        try:
            result = self._verify_rule(rule)
        except:  # noqa: E722
            return VerificationResult(ResultEnum.error)
        return VerificationResult(result)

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


def format_rule_number(number: int, number_of_rules: int) -> str:
    width = len(str(number_of_rules))
    return str(number).rjust(width)


def format_rule(rule: Rule) -> str:
    return f"{rule.type.name} {rule.role} to {rule.operation.name} {rule.resource}"


def format_result(result: VerificationResult) -> str:
    if result.is_success():
        colour = "green"
    else:
        colour = "red"
    return click.style(str(result), fg=colour)


def format_summary(verification_results: List[VerificationResult]) -> str:
    counter: Counter[str] = Counter()

    for result in verification_results:
        counter[result.outcome] += 1

    summary = "\nSummary:\n"
    summary += f"    {' | '.join(enum + ': ' + str(counter[enum]) for enum in ResultEnum)}"

    return summary


def any_issues(verification_results: List[VerificationResult]) -> bool:
    for result in verification_results:
        if not result.is_success():
            return True
    return False


@click.command("verify-data-access")
@click.argument("rules_file_path")
def main(rules_file_path: str):
    quiet_logging()

    rules = read_rule_file(rules_file_path)

    number_of_rules = len(rules)
    print(f"Checking {number_of_rules} rules\n")

    verification_results = []

    with establish_snowflake_connection() as snowflake:
        verifier = RuleVerifier(snowflake)
        for number, rule in enumerate(rules, 1):
            print(f"{format_rule_number(number, number_of_rules)} - {format_rule(rule)}", end=": ")
            result = verifier.verify(rule)
            print(format_result(result))
            verification_results.append(result)

    print(format_summary(verification_results))

    sys.exit(any_issues(verification_results))


def establish_snowflake_connection():
    kwargs = {"user": os.environ["SNOWFLAKE_USER"], "account": os.environ["SNOWFLAKE_ACCOUNT"]}
    if "SNOWFLAKE_PASSWORD" in os.environ:
        kwargs["password"] = os.environ["SNOWFLAKE_PASSWORD"]
    else:
        kwargs["authenticator"] = "externalbrowser"
    snowflake = sonder_snowflake.SonderSnowflake(**kwargs)
    return snowflake


def quiet_logging():
    logger = logging.getLogger("snowflake")
    logger.setLevel(logging.WARNING)
    logger = logging.getLogger("dengbase")
    logger.setLevel(logging.CRITICAL)


if __name__ == "__main__":
    main()
