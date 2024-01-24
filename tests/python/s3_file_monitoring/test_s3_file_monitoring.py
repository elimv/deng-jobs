import boto3
import unittest
from datetime import datetime
from moto import mock_s3
from s3_file_monitoring import get_last_updated_date


class TestGetLastUpdatedDate(unittest.TestCase):
    @mock_s3
    def test_get_last_updated_date(self):
        # Set up the mock S3 environment
        conn = boto3.resource("s3", region_name="us-west-2")
        conn.create_bucket(Bucket="test_bucket")

        # Create a test object in the bucket
        conn.Object("test_bucket", "test_folder/test_file").put(
            Body="test content", LastModified=datetime(2022, 1, 1)
        )

        # Call the function with the mocked S3 environment
        result = get_last_updated_date("test_bucket", "test_folder")

        # Assert that the function returned the correct date
        self.assertEqual(result, datetime(2022, 1, 1).date())

    @mock_s3
    def test_get_last_updated_date_no_objects(self):
        # Set up the mock S3 environment with an empty bucket
        conn = boto3.resource("s3", region_name="us-west-2")
        conn.create_bucket(Bucket="test_bucket")

        # Call the function with the mocked S3 environment
        result = get_last_updated_date("test_bucket", "test_folder")

        # Assert that the function returned None
        self.assertEqual(result, None)


if __name__ == "__main__":
    unittest.main()
