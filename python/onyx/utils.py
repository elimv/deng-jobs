import os
from pathlib import Path
from typing import Union


def get_sftp_secret_name():
    return os.environ["SFTP_ONYX_SECRET_NAME"]


def get_sftp_inbound_path():
    return os.environ["SFTP_ONYX_INBOUND_PATH"]


def get_sftp_outbound_path():
    return os.environ["SFTP_ONYX_OUTBOUND_PATH"]


def get_snowflake_secret_name():
    return os.environ["SNOWFLAKE_SECRET_NAME"]


def get_s3_backup_bucket_name():
    return os.environ["S3_BACKUP_BUCKET_NAME"]


def get_slack_secret_name():
    return os.environ["SLACK_SECRET_NAME"]


def get_slack_channel_name():
    return os.environ["SLACK_CHANNEL_NAME"]


class FileReaderContainer:
    def __init__(self, file_path=Union[Path, str]):
        file_path = Path(file_path)

        self.file_path = file_path

    def __iter__(self):
        with self.file_path.open("r") as f:
            yield from f


class NoDefinedFileName(Exception):
    """Raised when the FileMeta has no defined File name"""
