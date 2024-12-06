import boto3
import os
import pytest
from moto import mock_aws

TARGET_S3_URI = "s3://target-bucket/summa/"
SOURCE_S3_URI = "s3://source-bucket"


@pytest.fixture(autouse=True)
def s3_uris(monkeypatch):
    monkeypatch.setenv("S3_TARGET_URI", TARGET_S3_URI)
    monkeypatch.setenv("S3_SOURCE_URI", SOURCE_S3_URI)


@pytest.fixture
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"


@pytest.fixture
def s3_client(aws_credentials):
    with mock_aws():
        conn = boto3.client("s3", region_name="us-east-1")
        yield conn


@pytest.fixture
def source_bucket(s3_client):
    s3_client.create_bucket(Bucket="source-bucket")
    yield s3_client


@pytest.fixture
def target_bucket(s3_client):
    s3_client.create_bucket(Bucket="target-bucket")
    yield s3_client
