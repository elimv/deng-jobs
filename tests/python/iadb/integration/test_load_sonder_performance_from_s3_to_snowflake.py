import re
from click.testing import CliRunner

import python.iadb.load_sonder_performance_from_s3_to_snowflake as load_to_snowflake


def test_end_to_end(mocked_sonder_snowflake, aws_credentials, test_bucket_name):
    runner = CliRunner()
    result = runner.invoke(
        load_to_snowflake.main,
    )
    assert result.exit_code == 0
    calls = mocked_sonder_snowflake.cs.execute.call_args_list
    copy_into_calls = [call for call in calls if "copy into" in call[0][0]]
    assert len(copy_into_calls) == 1
    args, kwargs = copy_into_calls[0]
    sql = args[0]
    params = args[1]

    pattern = re.compile(
        r"^\s*copy into identifier\(%\(database_schema_path\)s\)\s+"
        r"from %\(s3_path\)s\s+"
        r"credentials=\(\s+aws_key_id=%\(aws_key_id\)s\s+"
        r"aws_secret_key=%\(aws_secret_key\)s\s+"
        r"aws_token=%\(aws_session_token\)s\s*\)"
    )
    assert pattern.match(sql)

    assert (
        params["s3_path"] == "s3://test-bucket/investment_analyst_database/sonder_forecasting/"
        "sonder-building-bed-sleep-aggregation-with-additional-features.csv"
    )
    assert params["aws_key_id"] == aws_credentials.access_key_id
    assert params["aws_secret_key"] == aws_credentials.secret_access_key
    assert params["aws_session_token"] == aws_credentials.session_token
