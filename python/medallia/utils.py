import os
from pathlib import Path

RESOURCE_DIRECTORY = Path(__file__).parent / "resources"


def get_query_path_by_name(query_name: str):
    query_path = RESOURCE_DIRECTORY / f"{query_name}.sql"
    return query_path


def get_query_contents(query_path: Path):
    query = query_path.read_text()
    return query


def get_sftp_guest_secret_name() -> str:
    return os.environ["SFTP_GUEST_SECRET_NAME"]


def get_sftp_airbnb_secret_name() -> str:
    return os.environ["SFTP_AIRBNB_SECRET_NAME"]


def get_sftp_sonder_secret_name() -> str:
    return os.environ["SFTP_SONDER_SECRET_NAME"]


def get_sftp_star_rating_secret_name() -> str:
    return os.environ["SFTP_STAR_RATING_SECRET_NAME"]


def get_sftp_guest_remote_host_path() -> str:
    return os.environ["SFTP_GUEST_REMOTE_HOST_PATH"]


def get_sftp_sonder_remote_host_path() -> str:
    return os.environ["SFTP_SONDER_REMOTE_HOST_PATH"]


def get_sftp_airbnb_remote_host_path() -> str:
    return os.environ["SFTP_AIRBNB_REMOTE_HOST_PATH"]


def get_sftp_star_rating_remote_host_path() -> str:
    return os.environ["SFTP_STAR_RATING_REMOTE_HOST_PATH"]


def get_snowflake_secret_name() -> str:
    return os.environ["SNOWFLAKE_SECRET_NAME"]


def get_s3_backup_bucket_name() -> str:
    return os.environ["S3_BACKUP_BUCKET_NAME"]
