import json
from copy import deepcopy
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.postgres_hook import PostgresHook
from dengbase.sftp_hook import SFTPHook
from dengbase.slack_hook import SlackHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.ssh_hook import SSHHook
from pathlib import Path
from typing import Dict, Union


def get_secret(secret_name: str) -> Dict[str, str]:
    secret = SecretsManager().get_secret(secret_name=secret_name)
    return json.loads(secret)


def get_conn_args(secret_name: str, **kwargs) -> Dict[str, str]:
    secret = get_secret(secret_name=secret_name)
    conn_args = deepcopy(secret)
    conn_args.update(**kwargs)
    return conn_args


def get_sftp_hook_from_secret(secret_name: str, **kwargs: str) -> SFTPHook:
    conn_args = get_conn_args(secret_name=secret_name, **kwargs)

    ssh_hook = SSHHook(**conn_args)
    sftp_hook = SFTPHook(ssh_hook=ssh_hook)

    return sftp_hook


def get_postgres_hook_from_secret(secret_name: str, **kwargs: str):
    conn_args = get_conn_args(secret_name=secret_name, **kwargs)
    snowflake_hook = PostgresHook(**conn_args)
    return snowflake_hook


def get_snowflake_hook_from_secret(secret_name: str, **kwargs: str):
    conn_args = get_conn_args(secret_name=secret_name, **kwargs)
    snowflake_hook = SonderSnowflake(**conn_args)
    return snowflake_hook


def get_slack_hook_from_secret(secret_name: str, **kwargs):
    conn_args = get_conn_args(secret_name=secret_name, **kwargs)
    slack_hook = SlackHook(**conn_args)
    return slack_hook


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
