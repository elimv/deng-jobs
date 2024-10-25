import pytest
from dengbase.sonder_snowflake import SonderSnowflake
from pytest_snowflake.mock_snowflake import MockSnowflake
from snowflake.connector import ProgrammingError

from python.data_governance.verify_snowflake_role_access.models import (
    OperationEnum,
    Rule,
    RuleTypeEnum,
)
from python.data_governance.verify_snowflake_role_access.verifier import RuleVerifier


@pytest.fixture
def select_rule() -> Rule:
    rule = Rule(
        type=RuleTypeEnum.allow,
        role="test-role",
        operation=OperationEnum.select,
        resource="db.schema.table",
        reason="This is a test rule",
    )
    return rule


def test_verifier_passes_select_rule_when_data_is_accessible(
    snowfake: MockSnowflake, select_rule: Rule
):
    snowfake.register_query_from_data(
        query="USE ROLE IDENTIFIER(%s)", params=(select_rule.role,), data=[]
    )
    snowfake.register_query_from_data(
        query="SELECT * FROM IDENTIFIER(%s) LIMIT 0",
        params=(select_rule.resource,),
        data=[],
    )

    sonder_snowflake = SonderSnowflake()
    verifier = RuleVerifier(sonder_snowflake)
    result = verifier.verify(select_rule)

    assert result.outcome == "success"


def test_verifier_results_in_error_when_role_cannot_be_used(
    snowfake: MockSnowflake, select_rule: Rule
):
    error = ProgrammingError(
        errno=2043,
        sqlstate="02000",
        msg="SQL compilation error:\nObject does not exist, or operation cannot be performed.",
    )
    snowfake.register_failing_query(
        query="USE ROLE IDENTIFIER(%s)", params=(select_rule.role,), error=error
    )

    sonder_snowflake = SonderSnowflake()
    verifier = RuleVerifier(sonder_snowflake)
    result = verifier.verify(select_rule)

    assert result.outcome == "error"


def test_verifier_fails_select_rule_when_data_cannot_be_accessed(
    snowfake: MockSnowflake, select_rule: Rule
):
    error = ProgrammingError(
        errno=2003,
        sqlstate="02000",
        msg="SQL compilation error:\nSchema 'DB.SCHEMA' does not exist or not authorized.",
    )
    snowfake.register_query_from_data(
        query="USE ROLE IDENTIFIER(%s)", params=(select_rule.role,), data=[]
    )
    snowfake.register_failing_query(
        query="SELECT * FROM IDENTIFIER(%s) LIMIT 0",
        params=(select_rule.resource,),
        error=error,
    )

    sonder_snowflake = SonderSnowflake()
    verifier = RuleVerifier(sonder_snowflake)
    result = verifier.verify(select_rule)

    assert result.outcome == "failure"
