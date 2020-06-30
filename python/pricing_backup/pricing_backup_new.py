import os
from datetime import date
from sonder_snowflake import SonderSnowflake
from jinja2 import Template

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
                          role='PROD_WRITEREAD',
                          database='dwh',
                          schema='dashboards')

    today = date.today()
    formatted_today = today.strftime("%Y-%m-%d")
    sql = sql.format(recorded_at=formatted_today)
    print(sql)
    DWH.execute(sql)
