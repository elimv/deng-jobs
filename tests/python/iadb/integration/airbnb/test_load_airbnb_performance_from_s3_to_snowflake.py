import json
import pytest
import re
from click.testing import CliRunner
from typing import Any, Dict, List

import python.iadb.airbnb.load_airbnb_performance_from_s3_to_snowflake as load_to_snowflake


def create_manifest(cities: List[str]) -> Dict[str, Any]:
    job_run_name = "job-run_2021-01-07T03:34:42"
    city_results = []
    manifest: Dict[str, Any] = {"job_run": job_run_name}
    for city in cities:
        formatted_city_name = city.lower().replace(" ", "_")
        entry = {
            "city": city,
            "file_name": f"{formatted_city_name}-augmented-airbnb-data.csv",
            "job_run": "job-run_2021-01-07T03:34:42",
        }
        city_results.append(entry)
    manifest["city_results"] = city_results
    return manifest


@pytest.mark.parametrize("cities", [[], ["New Orleans"], ["Montreal", "New Orleans"]])
def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    aws_credentials,
    test_bucket_name,
    cities,
):
    mocked_sonder_snowflake.allow_non_registered_queries = True

    manifest = create_manifest(cities)

    # Put manifest to S3
    s3_connection.put_string_to_s3(
        json.dumps(manifest, indent=2),
        bucket=test_bucket_name,
        key=(
            "investment_analyst_database/airbnb_forecasting/"
            "airbnb-performance-results-manifest.json"
        ),
    )

    runner = CliRunner()
    result = runner.invoke(load_to_snowflake.main)
    assert result.exit_code == 0
    executed_query_and_params = [
        (query, params)
        for query, params in mocked_sonder_snowflake.queries_executed
        if "copy into" in query
    ]
    assert len(executed_query_and_params) == len(cities)
    for city_info, (query, params) in zip(manifest["city_results"], executed_query_and_params):
        pattern = re.compile(
            r"^\s*copy into identifier\(%\(database_schema_path\)s\)\s+"
            r"from %\(s3_path\)s\s+"
            r"credentials=\(\s+aws_key_id=%\(aws_key_id\)s\s+"
            r"aws_secret_key=%\(aws_secret_key\)s\s+"
            r"aws_token=%\(aws_session_token\)s\s*\)"
        )
        assert pattern.match(query)

        assert params["s3_path"] == (
            "s3://test-bucket/investment_analyst_database/airbnb_forecasting/"
            f"{city_info['job_run']}/{city_info['file_name']}"
        )
        assert params["aws_key_id"] == aws_credentials.access_key_id
        assert params["aws_secret_key"] == aws_credentials.secret_access_key
        assert params["aws_session_token"] == aws_credentials.session_token
