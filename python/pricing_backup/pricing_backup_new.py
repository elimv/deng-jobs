import os
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake
from jinja2 import Template
from dengbase.util import Util

LOG = Util.get_logger(__name__)
DELETE_CURR_SNAPSHOT = "DELETE FROM {} WHERE SNAPSHOT_DATE = '{}'::date"
SNOWFLAKE_SCHEMA_TABLE = "dashboards.price_histories_new"

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


if __name__ == '__main__':

    database = os.getenv('DATABASE')
    schema_path = os.path.join(os.path.dirname(__file__),
                               'pricing_backup_new.sql')
    dir_path = os.path.dirname(os.path.realpath(__file__))
    sql = _read_file(dir_path, schema_path)
    sql = Template(sql).render(database=database)
    DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                          password=os.environ['SNOWFLAKE_PASSWORD'],
                          warehouse='PROD_ETL',
                          account='yq44389.us-east-1',
                          role='DATA')

    today = date.today()
    formatted_today = today.strftime("%Y-%m-%d")

    snowflake_table_name = database.upper() + "." + SNOWFLAKE_SCHEMA_TABLE.upper()
    delete_snapshot_sql = DELETE_CURR_SNAPSHOT.format(snowflake_table_name, formatted_today)
    LOG.info("deleting " + str(formatted_today) + " snapshot date... %s", delete_snapshot_sql)
    DWH.execute(delete_snapshot_sql)
    sql = sql.format(recorded_at=formatted_today)
    LOG.info(sql)
    DWH.execute(sql)
