import click
import logging
import os
import pydantic
import sys
import yaml
from dengbase import sonder_snowflake
from typing import List

from python.data_governance.verify_snowflake_role_access import output_utils
from python.data_governance.verify_snowflake_role_access.models import Rule, VerificationResult
from python.data_governance.verify_snowflake_role_access.verifier import RuleVerifier

# The snowflake warehouse specified needs to be usable by all possible roles
# We set it to the BI_TEAM warehouse is granted to the `PUBLIC` role,
# which makes it usable by all roles
SNOWFLAKE_WAREHOUSE = "DATA_XS"


@click.command("verify-data-access")
@click.argument("rules_file_path")
@click.option(
    "-v",
    "--verbose",
    default=False,
    is_flag=True,
    show_default=True,
    help="Show additional information",
)
def main(rules_file_path: str, verbose: bool):
    quiet_logging()

    try:
        rules = read_rule_file(rules_file_path)
    except pydantic.ValidationError as exc:
        print("Could not load rules file!")
        print(exc)
        sys.exit(1)

    number_of_rules = len(rules)
    print(f"Checking {number_of_rules} rules\n")

    verification_results = []

    with establish_snowflake_connection() as snowflake:
        verifier = RuleVerifier(snowflake)
        for number, rule in enumerate(rules, 1):
            print(
                f"{output_utils.format_rule_number(number, number_of_rules)} - "
                f"{output_utils.format_rule(rule)}",
                end=": ",
            )
            result = verifier.verify(rule)
            print(output_utils.format_result(result, verbose))
            verification_results.append(result)

    print(output_utils.format_summary(verification_results))

    sys.exit(int(any_issues(verification_results)))


def quiet_logging():
    logger = logging.getLogger("snowflake")
    logger.setLevel(logging.WARNING)
    logger = logging.getLogger("dengbase")
    logger.setLevel(logging.CRITICAL)


def read_rule_file(rule_file_path: str) -> List[Rule]:
    print(f"Reading {rule_file_path}")
    with open(rule_file_path, "r") as ff:
        rule_file_data = yaml.safe_load(ff)

    return [Rule(**data) for data in rule_file_data["rules"]]


def establish_snowflake_connection() -> sonder_snowflake.SonderSnowflake:
    kwargs = {
        "user": os.environ["SNOWFLAKE_USER"],
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "warehouse": SNOWFLAKE_WAREHOUSE,
    }
    if "SNOWFLAKE_PASSWORD" in os.environ:
        kwargs["password"] = os.environ["SNOWFLAKE_PASSWORD"]
    else:
        # Authenticate with an external browser when the CLI is run locally
        kwargs["authenticator"] = "externalbrowser"
    snowflake = sonder_snowflake.SonderSnowflake(**kwargs)
    return snowflake


def any_issues(verification_results: List[VerificationResult]) -> bool:
    for result in verification_results:
        if not result.is_success():
            return True
    return False


if __name__ == "__main__":
    main()
