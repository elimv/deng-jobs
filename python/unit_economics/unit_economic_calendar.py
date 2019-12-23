import os
import sys
from datetime import date, timedelta
from sonder_snowflake import SonderSnowflake


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    print(output)
    return output


if __name__ == '__main__':
    folder_name = str(sys.argv[1])
    schema_path = os.path.join(os.path.dirname(__file__), 'query.sql')
    dir_path = os.path.dirname(
        os.path.realpath(__file__)) + "/" + "{}".format(folder_name)
    sql = _read_file(dir_path, schema_path)
    DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                          password=os.environ['SNOWFLAKE_PASSWORD'],
                          warehouse='PROD_ETL',
                          account='yq44389.us-east-1',
                          role='PROD_WRITEREAD',
                          database='prod_repl',
                          schema='dashboards')

    today = date.today()
    formatted_today = (today - timedelta(days=1)).strftime("%Y%m%d")
    sql = sql.format(snapshot_yyyymmdd=formatted_today)
    print(sql)
    #DWH.execute(sql)
