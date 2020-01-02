import json
import table_schema
from util import os

from sonder_snowflake import SonderSnowflake

s3_bucket = 'sonder-datalake-prod'

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='rategain')

def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

rategain_tables = [
    {
        'dwh_table': 'rategain.rategain_city_mapping',
        'ref_folder': 'rm_platform/rategain_city_mapping',
        'schema': 'schemas/rategain_city_mapping.json',
        'query': 'queries/rategain_city_mapping.sql'
    },
    {
        'dwh_table': 'rategain.hotellist_neighborhood',
        'ref_folder': 'rm_platform/rategain_hotellist_neighborhood',
        'schema': 'schemas/hotellist_neighborhood.json',
        'query': 'queries/hotellist_neighborhood.sql'
    }
]

for entry in rategain_tables:
    s3_folder_ref = entry['ref_folder']
    s3_path = s3_bucket + '/' + s3_folder_ref
    print("Working on S3 location: s3://" + s3_path)
    namespace, table = entry['dwh_table'].split('.')
    schema_path = entry['schema']

    print("Working on schema: ")
    print(namespace)
    print("Working on table: ")
    print(table)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    print(dir_path)
    schema_json = json.loads(read_file(dir_path, schema_path))
    print(schema_json)
    schema = table_schema.TableSchema.from_dict(schema_json)
    print(schema)
    print(type(schema_json))
    print(schema.to_dict())
    print(type(schema.to_dict()))
