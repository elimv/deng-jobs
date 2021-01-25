import os
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from jinja2 import Template
from pathlib import Path

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

snowflake_default_config = get_snowflake_default_config()

LOG = Util.get_logger(__name__)
DELETE_CURR_SNAPSHOT = "DELETE FROM {} WHERE SNAPSHOT_DATE = '{}'::date"
SNOWFLAKE_SCHEMA_TABLE = "dashboards.price_histories_new"


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


if __name__ == "__main__":

    database = os.environ["DATABASE"]
    schema_path = "pricing_backup_new.sql"
    dir_path = str(Path(__file__).parent)

    sql = _read_file(dir_path, schema_path)
    sql = Template(sql).render(database=database)

    DWH = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="PROD_ETL",
        account="yq44389.us-east-1",
        role="DATA",
        schema=snowflake_default_config.schema,
        database=snowflake_default_config.database,
    )

    today = date.today()
    formatted_today = today.strftime("%Y-%m-%d")

    snowflake_table_name = database.upper() + "." + SNOWFLAKE_SCHEMA_TABLE.upper()
    delete_snapshot_sql = DELETE_CURR_SNAPSHOT.format(snowflake_table_name, formatted_today)
    LOG.info("deleting " + str(formatted_today) + " snapshot date... %s", delete_snapshot_sql)
    DWH.execute(delete_snapshot_sql)
    sql = sql.format(recorded_at=formatted_today)
    LOG.info(sql)
    DWH.execute(sql)
