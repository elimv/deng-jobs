from dataclasses import dataclass

import os
from dengbase.sonder_snowflake import SonderSnowflake


@dataclass
class DWHConnectionParams:
    user: str
    password: str
    warehouse: str
    account: str
    role: str


def get_sonder_snowflake():
    connection_params = _get_dwh_connection_params()
    sonder_snowflake = SonderSnowflake(
        user=connection_params.user,
        password=connection_params.password,
        warehouse=connection_params.warehouse,
        account=connection_params.account,
        role=connection_params.role,
    )
    return sonder_snowflake


def _get_dwh_connection_params():
    return DWHConnectionParams(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
    )
