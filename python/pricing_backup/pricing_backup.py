import os
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

snowflake_default_config = get_snowflake_default_config()


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


if __name__ == "__main__":
    schema_path = "backfill.sql"
    dir_path = str(Path(__file__).parent)
    sql = _read_file(dir_path, schema_path)
    DWH = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="PROD_ETL",
        account=snowflake_default_config.account,
        role=snowflake_default_config.role,
        database="dwh",
        schema="dashboards",
    )
    today = date.today()
    formatted_today = today.strftime("%Y%m%d")
    sql = sql.format(YYYYMMDD=formatted_today)
    print(sql)
    DWH.execute(sql)
