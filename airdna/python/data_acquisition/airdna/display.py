import click
import textwrap
from typing import List

from airdna.python.data_acquisition.airdna.validator import ValidationOutcome, ValidationResult


def display_validation_results(validation_results: List[ValidationResult]) -> None:
    issues = _get_validation_issues(validation_results)

    if not len(issues):
        click.secho("  No issues found", fg="green", bold=True)
        return

    for validation_result in validation_results:
        if validation_result.outcome == ValidationOutcome.ERROR:
            click.secho(
                textwrap.indent(str(validation_result), prefix="  "),
                err=True,
                fg="red",
                bold=True,
            )


def _get_validation_issues(validation_results: List[ValidationResult]) -> List[ValidationResult]:
    return [
        validation_result
        for validation_result in validation_results
        if validation_result.outcome == ValidationOutcome.ERROR
    ]
