import pathlib
import re
from click.testing import CliRunner
from typing import NamedTuple

import python.iadb.hotel.smith_travel_research.census.load_str_census_data as load_census

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


class ExtractedCensusFile(NamedTuple):
    census_group: str
    name: str


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    aws_credentials,
    test_bucket_name,
):
    mocked_sonder_snowflake.allow_non_registered_queries = True

    # Put extracted census files to S3
    base_s3_folder = (
        "investment_analyst_database/hotel_forecasting/smith_travel_research/census/csv_extract"
    )
    data_files = [
        ExtractedCensusFile(
            census_group="existing",
            name="Pipeline_Existing_UnderRenovation_Database_CAN_September_2020_existing.csv",
        ),
        ExtractedCensusFile(
            census_group="existing",
            name="Pipeline_Existing_UnderRenovation_Database_US_August_2020_existing.csv",
        ),
        ExtractedCensusFile(
            census_group="pipeline",
            name="Pipeline_Existing_UnderRenovation_Database_CAN_September_2020_pipeline.csv",
        ),
        ExtractedCensusFile(
            census_group="pipeline",
            name="Pipeline_Existing_UnderRenovation_Database_US_August_2020_pipeline.csv",
        ),
    ]
    for data_file in data_files:
        path = RESOURCES_DIRECTORY / data_file.name
        s3_key = f"{base_s3_folder}/{data_file.census_group}/{data_file.name}"
        s3_connection.put_file_path_to_s3(
            path=str(path),
            bucket=test_bucket_name,
            key=s3_key,
        )

    runner = CliRunner()
    result = runner.invoke(load_census.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get all calls to `execute` and make sure we called with a "COPY INTO" query
    # for each data file
    executed_queries = mocked_sonder_snowflake.queries_executed
    copy_into_queries = [
        (query, params) for query, params in executed_queries if "copy into" in query
    ]

    assert len(copy_into_queries) == len(data_files)
    for data_file, (query, params) in zip(data_files, copy_into_queries):

        pattern = re.compile(
            r"^\s*copy into identifier\(%\(database_schema_path\)s\)\s+"
            r"from %\(s3_path\)s\s+"
            r"credentials=\(\s+aws_key_id=%\(aws_key_id\)s\s+"
            r"aws_secret_key=%\(aws_secret_key\)s\s+"
            r"aws_token=%\(aws_session_token\)s\s*\)"
        )
        assert pattern.match(query)

        assert params["s3_path"] == (
            f"s3://{test_bucket_name}/{base_s3_folder}/{data_file.census_group}/{data_file.name}"
        )
        assert params["aws_key_id"] == aws_credentials.access_key_id
        assert params["aws_secret_key"] == aws_credentials.secret_access_key
        assert params["aws_session_token"] == aws_credentials.session_token
