import boto3
import pytest
from click.testing import CliRunner
from datetime import date
from moto import mock_aws
from moto.server import ThreadedMotoServer
from time import sleep

from python.bluesky.move_rna_from_s3_sftp import generate_destination_key, generate_source_key
from python.bluesky.sync_s3_buckets import generate_source_prefix, generate_target_prefix


@pytest.fixture
def cli_runner():
    return CliRunner()


@pytest.fixture
def sample_report_csv_body():
    return b"date,revenue,occupancy\n2024-12-05,1000,85\n2024-12-06,1200,90\n"


@pytest.fixture
def marriott_report_factory(sample_report_csv_body):
    def factory(*, source_bucket_name: str, report_date: date, feed_name: str, owner_id: str):
        source_key_prefix = generate_source_prefix(owner_id, feed_name, report_date)
        source_key = f"{source_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        target_key_prefix = generate_target_prefix(feed_name, report_date)
        target_key = f"{target_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        return {
            "source_bucket_name": source_bucket_name,
            "report_date": report_date,
            "feed_name": feed_name,
            "owner_id": owner_id,
            "report_csv_body": sample_report_csv_body,
            "source_key": source_key,
            "target_key": target_key,
        }

    return factory


@pytest.fixture
def rna_report_factory(sample_report_csv_body):
    def factory(*, report_name: str, report_date: date):
        # additional report data is appended to help with testing S3 ETags
        additional_report_data = str.encode(f"{report_date.strftime('%Y-%m-%d')}, 900, 90\n")
        source_key = generate_source_key("test", f"{report_name}.csv")
        target_key = generate_destination_key(report_name, report_date)
        return {
            "report_name": report_name,
            "report_date": report_date,
            "report_csv_body": sample_report_csv_body + additional_report_data,
            "source_key": source_key,
            "target_key": target_key,
        }

    return factory


@pytest.fixture(scope="session")
def moto_server():
    """Fixture to run a mocked AWS server for testing."""
    # Note: pass `port=0` to get a random free port.
    server = ThreadedMotoServer(port=0)
    server.start()
    host, port = server.get_host_and_port()
    yield f"http://{host}:{port}"
    server.stop()
    sleep(2)


@pytest.fixture()
def set_moto_server_env_vars(moto_server, monkeypatch):
    monkeypatch.setenv("AWS_ENDPOINT_URL", moto_server)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFpLT_REGION", "us-east-1")


@pytest.fixture
def mock_s3(moto_server, set_moto_server_env_vars):
    with mock_aws():
        mock_s3 = boto3.client("s3", endpoint_url=moto_server)
        yield mock_s3
