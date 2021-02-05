from datetime import datetime
from typing import Union

from python.medallia.queries import guest_query as GUEST_QUERY
from python.medallia.utils import (
    get_sftp_guest_secret_name,
    get_snowflake_secret_name,
    push_csv_file_to_sftp,
    save_query,
)

from python.utils.hook_adapter import get_sftp_hook_from_secret, get_snowflake_hook_from_secret


def driver(date: datetime):
    snowflake_secret_name = get_snowflake_secret_name()
    snowflake_hook = get_snowflake_hook_from_secret(
        snowflake_secret_name,
    )

    sftp_guest_secret_name = get_sftp_guest_secret_name()
    sftp_hook = get_sftp_hook_from_secret(sftp_guest_secret_name)

    str_date_representation = date.strftime("%Y%m%d")

    file_name = f"guest_file_{str_date_representation}.csv"

    save_query(snowflake_hook=snowflake_hook, query=GUEST_QUERY, local_file_path=file_name)
    push_csv_file_to_sftp(
        sftp_hook=sftp_hook, local_file_path=file_name, remote_file_path=file_name
    )
