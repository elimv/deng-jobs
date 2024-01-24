import boto3
import moto
import unittest
from datetime import datetime, timezone
from moto import mock_s3

from python.s3_file_monitoring.s3_file_monitoring import get_last_updated_date


class TestGetLastUpdatedDate(unittest.TestCase):
    @mock_s3
    def test_get_last_updated_date(self):
        # Set up the mock S3 environment
        conn = boto3.resource("s3", region_name="us-east-1")
        bucket_name = "test_bucket"
        bucket = conn.create_bucket(Bucket=bucket_name)

        # Create a test file
        file_content = "test content"
        file_key = "test_folder/test_file"

        # Put the file in the bucket
        bucket.put_object(Bucket=bucket_name, Body=file_content, Key=file_key)
        key = (
            moto.s3.models.s3_backends["123456789012"]["global"].buckets[bucket_name].keys[file_key]
        )
        key.last_modified = datetime(2024, 1, 20, tzinfo=timezone.utc)

        max_allowed_date = datetime(2024, 1, 15)
        # Call the function with the mocked S3 environment
        result = get_last_updated_date("test_bucket", "test_folder", max_allowed_date)

        # Assert that the function returned the correct date
        self.assertEqual(result, datetime(2024, 1, 20, tzinfo=timezone.utc))

    @mock_s3
    def test_get_last_updated_date_before_max_allowed_date(self):
        # Set up the mock S3 environment
        conn = boto3.resource("s3", region_name="us-east-1")
        bucket_name = "test_bucket"
        bucket = conn.create_bucket(Bucket=bucket_name)

        # Create a test file
        file_content = "test content"
        file_key = "test_folder/test_file"

        # Put the file in the bucket
        bucket.put_object(Bucket=bucket_name, Body=file_content, Key=file_key)
        key = (
            moto.s3.models.s3_backends["123456789012"]["global"].buckets[bucket_name].keys[file_key]
        )
        key.last_modified = datetime(2024, 1, 10, tzinfo=timezone.utc)

        max_allowed_date = datetime(2024, 1, 15)
        # Call the function with the mocked S3 environment
        result = get_last_updated_date("test_bucket", "test_folder", max_allowed_date)

        # Assert that the function returned None
        self.assertEqual(result, None)

    @mock_s3
    def test_get_last_updated_date_no_objects(self):
        # Set up the mock S3 environment with an empty bucket
        conn = boto3.resource("s3", region_name="us-east-1")
        conn.create_bucket(Bucket="test_bucket")

        max_allowed_date = datetime(2024, 1, 15)
        # Call the function with the mocked S3 environment
        result = get_last_updated_date("test_bucket", "test_folder", max_allowed_date)

        # Assert that the function returned None
        self.assertEqual(result, None)


if __name__ == "__main__":
    unittest.main()
