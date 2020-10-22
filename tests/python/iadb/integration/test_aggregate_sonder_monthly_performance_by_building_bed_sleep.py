from click.testing import CliRunner
import pandas as pd

from python.iadb import (
    aggregate_sonder_monthly_performance_by_building_bed_sleep as building_aggregation,
)
from python.iadb import utils


def test_end_to_end(
    s3_connection,
    prepared_data,
    aggregated_building_data,
):
    source = utils.S3Location(bucket="test-bucket", key="path/to/unit_performance.csv")
    s3_connection.create_bucket(Bucket=source.bucket)

    destination = utils.S3Location(
        bucket="test-bucket", key="path/to/building_performance.csv"
    )
    s3_connection.create_bucket(Bucket=destination.bucket)

    # Put data to S3
    put_dataframe_csv_to_s3(prepared_data, s3_connection, source)

    runner = CliRunner()
    result = runner.invoke(building_aggregation.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, aggregated_building_data)


def put_dataframe_csv_to_s3(
    prepared_data: pd.DataFrame, s3_connection, location: utils.S3Location
) -> None:
    csv_string = prepared_data.to_csv(index=False)
    body = csv_string.encode("utf-8")
    s3_connection.put_object(Bucket=location.bucket, Key=location.key, Body=body)
