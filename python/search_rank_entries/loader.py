import os
import json
from os import path
from dengbase.util import Util
from dengbase.sonder_snowflake import SonderSnowflake

LOG = Util.get_logger(__name__)

SCHEMA_PATH = "table_schema.json"
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='dwh_writeread',
                      database='dwh',
                      schema='importio')


def load(dataframe, channel):
    schema = _write_schema()
    # Create table if it doesn't exist
    _find_or_create_table(schema)

    # If we made it this far without an exception,
    # should be safe to wipe existing records...
    LOG.info("Wiping existing records from table...")
    DWH.execute("""
    DELETE FROM {database}.{schema}.{table}
    WHERE observation_date = current_date
    AND channel = '{channel}'
    """.format(table=schema['tablename'],
               schema=schema['schema'],
               database=schema['database'],
               channel=channel))

    # Write new records
    LOG.info("Writing new data to table...")
    DWH.insert_from_df(df=dataframe, schema=schema, if_exists='append')


def _find_or_create_table(schema):
    DWH.create_table(table_schema=schema, env="", if_not_exists=True)


def _write_schema():
    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(_read_file(dir_path, SCHEMA_PATH))
    return schema_json


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output
