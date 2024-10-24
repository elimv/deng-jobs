import pytest
import yaml
from click.testing import CliRunner

from python.data_governance.verify_snowflake_role_access import main as cli
from python.data_governance.verify_snowflake_role_access.models import (
    ResultEnum,
    VerificationResult,
)


@pytest.fixture(autouse=True)
def environment(monkeypatch, snowfake):
    monkeypatch.setenv("SNOWFLAKE_USER", "snow-user")
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "snow-account")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "snow-pass")


@pytest.fixture
def mock_verifier(mocker):
    # By default, there is no side effect so the `verify` method cannot be called unless
    # set my the test function
    mocked_verify = mocker.patch.object(cli.RuleVerifier, "verify", side_effect=[])
    return mocked_verify


@pytest.fixture
def valid_rules(tmp_path):
    rules = [
        {
            "type": "allow",
            "role": "role-name",
            "operation": "select",
            "resource": "snowflake-table",
            "reason": "This rule is for testing",
        }
    ]
    rules_file = tmp_path / "rules.yml"
    rules_file.write_text(yaml.safe_dump({"rules": rules}))
    return rules_file


@pytest.fixture
def invalid_rules(tmp_path):
    rules = [
        {
            "type": "invalid-type",
            "role": "role-name",
            "operation": "select",
            "resource": "snowflake-table",
            "reason": "This rule is for testing",
        }
    ]
    rules_file = tmp_path / "rules.yml"
    rules_file.write_text(yaml.safe_dump({"rules": rules}))
    return rules_file


@pytest.mark.parametrize("results,exit_code", [(["success"], 0), (["failure"], 1), (["error"], 1)])
def test_cli_with_valid_rules(valid_rules, mock_verifier, results, exit_code):
    mock_verifier.side_effect = [VerificationResult(ResultEnum[result]) for result in results]
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(valid_rules)])
    assert result.exit_code == exit_code


def test_cli_with_invalid_rules(invalid_rules):
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(invalid_rules)], catch_exceptions=False)
    assert result.exit_code == 1
