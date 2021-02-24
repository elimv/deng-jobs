import os
from pathlib import Path
from typing import Union


def get_sftp_secret_name():
    return os.environ["SFTP_SECRET_NAME"]


def get_snowflake_secret_name():
    return os.environ["SNOWFLAKE_SECRET_NAME"]


def get_s3_backup_bucket_name():
    return os.environ["S3_BACKUP_BUCKET_NAME"]


class FileReaderContainer:
    def __init__(self, file_path=Union[Path, str]):
        if isinstance(file_path, str):
            file_path = Path(file_path)

        self.file_path = file_path

    def __iter__(self):
        with self.file_path.open("r") as f:
            for line in f:
                yield line
