import configparser
import pytest
import re
from click.testing import CliRunner
from typing import NamedTuple

import python.iadb.load_sonder_performance_from_s3_to_snowflake as load_to_snowflake


class AwsCredentials(NamedTuple):
    access_key_id: str
    secret_access_key: str
    session_token: str


@pytest.fixture
def aws_credentials(tmp_path, monkeypatch):
    # Delete any AWS credential environment variables if they already exist
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_SESSION_TOKEN", raising=False)
    monkeypatch.delenv("AWS_SECURITY_TOKEN", raising=False)

    # Create a credentials file that boto will find and read mocked credentials from
    aws_credentials = AwsCredentials(
        access_key_id="testing-access-key",
        secret_access_key="testing-secret",
        session_token="testing-token",
    )

    aws_profile_name = "testing-dev"
    credentials = configparser.ConfigParser()
    credentials[aws_profile_name] = {
        "aws_access_key_id": aws_credentials.access_key_id,
        "aws_secret_access_key": aws_credentials.secret_access_key,
        "aws_session_token": aws_credentials.session_token,
    }

    credentials_file = tmp_path / "credentials"
    with credentials_file.open("w") as ff:
        credentials.write(ff)

    monkeypatch.setenv("AWS_PROFILE", aws_profile_name)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(credentials_file))

    return aws_credentials


def test_end_to_end(mocked_sonder_snowflake, aws_credentials, test_bucket_name):
    runner = CliRunner()
    result = runner.invoke(
        load_to_snowflake.main,
        catch_exceptions=False,
    )
    assert result.exit_code == 0
    calls = mocked_sonder_snowflake.cs.execute.call_args_list
    copy_into_calls = [call for call in calls if "copy into" in call[0][0]]
    assert len(copy_into_calls) == 1
    args, kwargs = copy_into_calls[0]
    sql = args[0]
    assert re.match(r"^\s*copy into test-iadb\.ia_forecasting\.updated_sonder_forecasting", sql)
    assert re.search(
        rf"from\s*'s3://{test_bucket_name}/"
        rf"investment_analyst_database/sonder_forecasting/"
        rf"sonder-building-bed-sleep-aggregation-with-additional-features.csv'",
        sql,
    )
    assert re.search(
        rf"credentials=\(aws_key_id='{aws_credentials.access_key_id}' *"
        rf"aws_secret_key='{aws_credentials.secret_access_key}' *"
        rf"aws_token='{aws_credentials.session_token}'\)",
        sql,
    )
