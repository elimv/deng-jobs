import pandas as pd
import re
from click.testing import CliRunner
from typing import NamedTuple

import python.iadb.hotel.load_str_hotel_performance_from_s3_to_snowflake as load_to_snowflake
from python.iadb.constants import Constants


class HotelDataFile(NamedTuple):
    data_frame: pd.DataFrame
    s3_key: str


def test_end_to_end(
    s3_connection,
    mocked_sonder_snowflake,
    aws_credentials,
    test_bucket_name,
    augmented_atlanta_001_str_hotel_data,
):
    mocked_sonder_snowflake.allow_non_registered_queries = True

    data_files = [
        HotelDataFile(
            data_frame=augmented_atlanta_001_str_hotel_data,
            s3_key=Constants.str_hotel_performance_augmented_with_features_s3_key,
        )
    ]
    # Put augmented hotel performance files to S3
    for data_file in data_files:
        s3_connection.put_dataframe_to_s3_as_csv(
            data_file.data_frame,
            bucket=test_bucket_name,
            key=data_file.s3_key,
        )

    runner = CliRunner()
    result = runner.invoke(load_to_snowflake.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get all calls to `execute` and make sure we called with a "COPY INTO" query
    # for each data file
    executed_query_and_params = [
        (query, params)
        for query, params in mocked_sonder_snowflake.queries_executed
        if "copy into" in query
    ]

    assert len(executed_query_and_params) == len(data_files)
    for data_file, (query, params) in zip(data_files, executed_query_and_params):
        pattern = re.compile(
            r"^\s*copy into identifier\(%\(database_schema_path\)s\)\s+"
            r"from %\(s3_path\)s\s+"
            r"credentials=\(\s+aws_key_id=%\(aws_key_id\)s\s+"
            r"aws_secret_key=%\(aws_secret_key\)s\s+"
            r"aws_token=%\(aws_session_token\)s\s*\)"
        )
        assert pattern.match(query)

        assert params["s3_path"] == (f"s3://{test_bucket_name}/{data_file.s3_key}")
        assert params["aws_key_id"] == aws_credentials.access_key_id
        assert params["aws_secret_key"] == aws_credentials.secret_access_key
        assert params["aws_session_token"] == aws_credentials.session_token
