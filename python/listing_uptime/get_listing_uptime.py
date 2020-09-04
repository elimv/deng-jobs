import os
import logging
import requests
import json
import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.aws.s3_hook import S3Hook
from jinja2 import Template

LOG = logging.getLogger(__name__)
database = os.getenv('DATABASE')
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=database,
                      schema='demand360')


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


dir_path = os.path.dirname(os.path.realpath(__file__))
TARGET_SCHEMA = json.loads(Template(read_file(dir_path, 'listing_uptime.json')).render(DATABASE=database))
s3_hook = S3Hook()
CHANNELS = ["TripAdvisor", "Expedia", "Homeaway", "Airbnb", "Bookingcom"]
NEWRELIC_ENDPOINT = "https://insights-api.newrelic.com/v1/accounts/2070358/query"
QUERY = "SELECT%20filter(count(*)%2C%20WHERE%20result%20%3D%20'SUCCESS')%20AS%20'Success%20Rate'%2C%20count(*)%20AS%20'Count'%20FROM%20SyntheticCheck%20"
TS_NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _get_newrelic_api_key():
    s3_key = s3_hook.read_key(key="api-master.json", bucket_name="data-config")
    return json.loads(s3_key)["newrelic_api_key"]


def get_uptime_data(channels, key):
    headers = {"content": "application/json", "X-Query-Key": key}
    query = NEWRELIC_ENDPOINT + "?nrql=" + QUERY + "WHERE%20monitorName%20LIKE%20\'Listings%3A%3A" + channel + "%25\'%20SINCE%201%20day%20ago"
    response = requests.get(query, headers=headers)
    if response.status_code != 200:
        LOG.info("api error: returned status code %s", response.status_code)
        raise RuntimeError("api error: returned status code %s",
                           response.status_code)
    else:
        data = json.loads(response.text)['results']
        insert_data = [str(v) for each in data for k, v in each.items()]
        return insert_data


def insert(cols, row, channel):
    row_str = ", ".join(row) + ", '" + channel + "', '" + TS_NOW + "'"
    query = """
    insert into {database}.{schema}.{table}({cols})
    values ({rows})
    """.format(schema=TARGET_SCHEMA['schema'],
               table=TARGET_SCHEMA['tablename'],
               database=TARGET_SCHEMA['database'],
               cols=', '.join(cols),
               rows=row_str)
    print(query)
    DWH.execute(query)


if __name__ == '__main__':
    DWH.create_table(TARGET_SCHEMA, env="", if_not_exists=True)
    api_key = _get_newrelic_api_key()
    cols = [columns[0] for columns in TARGET_SCHEMA['columns']]
    for channel in CHANNELS:
        row = get_uptime_data(channel, api_key)
        insert(cols, row, channel)
