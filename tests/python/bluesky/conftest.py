import boto3
import pytest
from click.testing import CliRunner
from datetime import datetime
from moto import mock_aws
from moto.server import ThreadedMotoServer


@pytest.fixture
def cli_runner():
    return CliRunner()


@pytest.fixture
def sample_report_csv_body():
    return b"date,revenue,occupancy\n2024-12-05,1000,85\n2024-12-06,1200,90\n"


@pytest.fixture
def marriott_report_factory(sample_report_csv_body):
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
def rna_report_factory(sample_report_csv_body):
    def factory(*, report_name: str, s3_object_datetime: datetime):
        # additional report data is appended to help with testing S3 ETags
        additional_report_data = str.encode(f"{s3_object_datetime.strftime('%Y-%m-%d')}, 900, 90\n")
        return {
            "report_name": report_name,
            "last_modified_date": s3_object_datetime,
            "report_csv_body": sample_report_csv_body + additional_report_data,
        }

    return factory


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
