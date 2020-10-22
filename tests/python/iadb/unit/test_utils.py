import pandas as pd

import python.iadb.utils
from python.iadb import utils


def test_push_to_s3(prepared_data, s3_connection):
    destination = utils.S3Location(
        bucket="test-bucket", key="path/to/datafile.csv"
    )

    s3_connection.create_bucket(Bucket=destination.bucket)

    python.iadb.utils.push_to_s3(prepared_data, destination=destination)

    retrieved = s3_connection.get_object(Bucket=destination.bucket, Key=destination.key)
    retrieved_df = pd.read_csv(retrieved["Body"], parse_dates=["month_date"])

    pd.testing.assert_frame_equal(retrieved_df, prepared_data)
