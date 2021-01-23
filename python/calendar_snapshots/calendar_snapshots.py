import os
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake

from python.utils.get_file_path import get_relative_file_path

if __name__ == "__main__":
    file_path = get_relative_file_path("query.sql", __file__)
    with open(file_path) as f:
        sql = f.read()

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
