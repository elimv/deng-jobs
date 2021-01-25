from dataclasses import dataclass

import os


@dataclass
class SnowflakeDefaultConfig:
    user: str
    account: str
    database: str
    schema: str
    role: str
    warehouse: str


dev_snowflake_default_config = SnowflakeDefaultConfig(
    user="datal_etl",
    account="yq44389.us-east-1",
    database="DWH_DEV",
    schema="public",
    role="DATA",
    warehouse="DATA_ETL",
)

prod_snowflake_default_config = SnowflakeDefaultConfig(
    user="datal_etl",
    account="yq44389.us-east-1",
    database="DWH",
    schema="public",
    role="DATA",
    warehouse="DATA",
)

config_env_default_config_mapping = {
    "prod": prod_snowflake_default_config,
    "dev": dev_snowflake_default_config,
}


def get_snowflake_default_config() -> SnowflakeDefaultConfig:
    config_env = os.environ["CONFIG_ENV"]

    snowflake_default_config = config_env_default_config_mapping[config_env]
    return snowflake_default_config
