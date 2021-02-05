import os
from dengbase.sftp_hook import SFTPHook
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Union


def get_snowflake_secret_name():
    return os.environ["SNOWFLAKE_SECRET_NAME"]


def get_sftp_guest_secret_name():
    return os.environ["SFTP_GUEST_SECRET_NAME"]


def get_sftp_airbnb_secret_name():
    return os.environ["SFTP_AIRBNB_SECRET_NAME"]


def get_sftp_sonder_secret_name():
    return os.environ["SFTP_SONDER_SECRET_NAME"]


def save_query(snowflake_hook: SonderSnowflake, query: str, local_file_path: str) -> None:
    snowflake_hook.output_to_csv(sql=query, output_file=local_file_path)


def push_csv_file_to_sftp(
    sftp_hook: SFTPHook, local_file_path: Union[str, Path], remote_file_path: str
) -> None:
    sftp_hook.copy(
        local_filepath=local_file_path,
        remote_file_path=remote_file_path,
        create_intermediate_dirs=True,
    )
