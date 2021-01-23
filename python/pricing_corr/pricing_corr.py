import os
import sys
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake

from python.utils.get_file_path import get_relative_file_path


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


if __name__ == "__main__":
    folder_name = str(sys.argv[1])
    schema_path = "query.sql"
    sql = _read_file(folder_name, schema_path)
    DWH = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="PROD_ETL",
        account="yq44389.us-east-1",
        role="DATA",
        database="prod_repl",
        schema="dashboards",
    )

    today = date.today()
    formatted_today = today.strftime("%Y%m%d")
    sql = sql.format(YYYYMMDD=formatted_today)
    print(sql)
    DWH.execute(sql)
