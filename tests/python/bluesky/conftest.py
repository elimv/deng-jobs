import boto3
import os
import pytest
from click.testing import CliRunner
from moto import mock_aws
from moto.server import ThreadedMotoServer


@pytest.fixture
def cli_runner():
    return CliRunner()


@pytest.fixture
def sample_report_csv_body():
    return b"date,revenue,occupancy\n2024-12-05,1000,85\n2024-12-06,1200,90\n"


@pytest.fixture
def report_factory(sample_report_csv_body):
    def factory(*, bucket_name, date, feed_name, owner_id):
        return {
            "bucket_name": bucket_name,
            "date": date,
            "feed_name": feed_name,
            "owner_id": owner_id,
            "report_csv_body": sample_report_csv_body,
        }

    return factory


@pytest.fixture
def sample_report_key():
    return "owner_franchise_feed_extract/owner_id/feed_name/dt=20241205/20241205_feed_name.csv"


@pytest.fixture(scope="module")
def moto_server():
    """Fixture to run a mocked AWS server for testing."""
    # Note: pass `port=0` to get a random free port.
    server = ThreadedMotoServer(port=0)
    server.start()
    host, port = server.get_host_and_port()
    yield f"http://{host}:{port}"
    server.stop()


@pytest.fixture(autouse=True)
def set_moto_server_env_vars(moto_server, monkeypatch):
    monkeypatch.setenv("AWS_ENDPOINT_URL", moto_server)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def mock_s3(moto_server):
    with mock_aws():
        mock_s3 = boto3.client("s3", endpoint_url=moto_server)
        yield mock_s3


def mock_s3_with_marriott_data(mock_s3_with_buckets, sample_report_csv_body, sample_report_key):
    mock_s3_with_buckets.put_object(
        Bucket=mock_s3_with_buckets["marriott_bucket_name"],
        Body=sample_report_csv_body,
        Key=sample_report_key,
    )
    return f"s3://{mock_s3_with_buckets['marriott_bucket_name']}/{sample_report_key}"
