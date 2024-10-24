import click
from collections import Counter
from typing import List

from python.data_governance.verify_snowflake_role_access.models import (
    ResultEnum,
    Rule,
    VerificationResult,
)


def format_rule_number(number: int, number_of_rules: int) -> str:
    width = len(str(number_of_rules))
    return str(number).rjust(width)


def format_rule(rule: Rule) -> str:
    return f"{rule.type.name} {rule.role} to {rule.operation.name} {rule.resource}"


def format_result(result: VerificationResult, verbose: bool) -> str:
    if result.is_success():
        colour = "green"
    else:
        colour = "red"
    output = click.style(result.outcome, fg=colour)
    if verbose and result.message:
        output += f"\n    {result.message}"
    return output


def format_summary(verification_results: List[VerificationResult]) -> str:
    counter: Counter[str] = Counter()

    for result in verification_results:
        counter[result.outcome] += 1

    summary = "\nSummary:\n"
    summary += f"    {' | '.join(enum + ': ' + str(counter[enum]) for enum in ResultEnum)}"

    return summary
