import boto3
import moto
import pytest
from datetime import datetime, timezone
from moto import mock_s3
from typing import Any

from python.s3_file_monitoring.s3_file_monitoring import get_last_updated_date


@pytest.fixture()
def s3_client():
    with mock_s3():
        # Set up the mock S3 environment
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="test_bucket_name")

        yield s3


def test_get_last_updated_date(s3_client: Any):

    # Create a test file
    file_content = "test content"
    file_key = "test_folder/test_file"

    # Put the file in the bucket
    s3_client.put_object(Bucket="test_bucket_name", Body=file_content, Key=file_key)
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["test_bucket_name"]
        .keys[file_key]
    )
    key.last_modified = datetime(2024, 1, 20, tzinfo=timezone.utc)

    max_allowed_date = datetime(2024, 1, 15)
    # Call the function with the mocked S3 environment
    result = get_last_updated_date("test_bucket_name", "test_folder", max_allowed_date)

    # Assert that the function returned the correct date
    assert result == datetime(2024, 1, 20, tzinfo=timezone.utc)


def test_get_last_updated_date_before_max_allowed_date(s3_client: Any):

    # Create a test file
    file_content = "test content"
    file_key = "test_folder/test_file"

    # Put the file in the bucket
    s3_client.put_object(Bucket="test_bucket_name", Body=file_content, Key=file_key)
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["test_bucket_name"]
        .keys[file_key]
    )
    key.last_modified = datetime(2024, 1, 10, tzinfo=timezone.utc)

    max_allowed_date = datetime(2024, 1, 15)
    # Call the function with the mocked S3 environment
    result = get_last_updated_date("test_bucket_name", "test_folder", max_allowed_date)

    # Assert that the function returned None
    assert result is None


def test_get_last_updated_date_no_objects(s3_client: Any):

    max_allowed_date = datetime(2024, 1, 15)
    # Call the function with the mocked S3 environment
    result = get_last_updated_date("test_bucket_name", "test_folder", max_allowed_date)

    # Assert that the function returned None
    assert result is None
