import pandas as pd

from python.iadb import utils


def test_push_to_s3(prepared_data, s3_connection):
    destination = utils.S3Location(
        bucket="test-bucket", key="path/to/datafile.csv"
    )

    s3_connection.create_bucket(Bucket=destination.bucket)

    utils.push_to_s3(prepared_data, destination=destination)

    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)


def test_pull_from_s3(prepared_data, s3_connection):
    source = utils.S3Location(
        bucket="test-bucket", key="path/to/datafile.csv"
    )

    s3_connection.create_bucket(Bucket=source.bucket)
    csv_string = prepared_data.to_csv(index=False)
    s3_connection.put_object(Bucket=source.bucket, Key=source.key, Body=csv_string)

    retrieved_df = utils.pull_from_s3(source=source)
    retrieved_df["month_date"] = pd.to_datetime(retrieved_df["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)
