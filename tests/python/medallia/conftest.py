import pandas as pd
import pytest
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from unittest.mock import MagicMock

from python.medallia.driver import FileTransfer, FileTransferMeta


@pytest.fixture(autouse=True)
def set_environment_vars(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")
    monkeypatch.setenv("SFTP_GUEST_SECRET_NAME", "fake/sftp/medallia_guest")
    monkeypatch.setenv("SFTP_AIRBNB_SECRET_NAME", "fake/sftp/medallia_airbnb")
    monkeypatch.setenv("SFTP_SONDER_SECRET_NAME", "fake/sftp_medallia_sonder")
    monkeypatch.setenv("SNOWFLAKE_SECRET_NAME", "fake/snowflake/medallia")
    monkeypatch.setenv("S3_BACKUP_BUCKET_NAME", "a-fake-bucket")

    monkeypatch.setenv("SFTP_GUEST_REMOTE_HOST_PATH", "GUEST_REMOTE_PATH")
    monkeypatch.setenv("SFTP_AIRBNB_REMOTE_HOST_PATH", "AIRBNB_REMOTE_PATH")
    monkeypatch.setenv("SFTP_SONDER_REMOTE_HOST_PATH", "SONDER_REMOTE_PATH")


@pytest.fixture(autouse=True)
def set_aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def dt():
    return datetime(2011, 2, 3, 4, 5)


@pytest.fixture
def file_transfer_meta(dt):
    return FileTransferMeta(dt=dt)


@pytest.fixture
def mocked_sonder_snowflake(mocker):
    mocker.patch("snowflake.connector.connect")
    sonder_snowflake = SonderSnowflake()
    yield sonder_snowflake


@pytest.fixture
def retrieved_data():
    return pd.DataFrame()


@pytest.fixture(scope="function")
def patched_file_transfer_meta(dt):
    class PatchedFileTransferMeta(FileTransferMeta):
        file_type = "patched"

        def get_sftp_remote_host_path(self) -> str:
            return "a_remote_path"

        def get_retrieval_query(self) -> str:
            return "file-contents"

    file_transfer_meta = PatchedFileTransferMeta(dt=dt)

    return file_transfer_meta


@pytest.fixture(scope="function")
def patched_file_transfer(patched_file_transfer_meta):
    mock_s3 = MagicMock()
    mock_sftp = MagicMock()
    mock_snowflake = MagicMock()

    class PatchedFileTransfer(FileTransfer):
        def get_sftp_hook(self):
            return mock_sftp

        def get_snowflake_hook(self):
            return mock_snowflake

        def get_s3_hook(self):
            return mock_s3

    file_transfer = PatchedFileTransfer(file_transfer_meta=patched_file_transfer_meta)

    return file_transfer
