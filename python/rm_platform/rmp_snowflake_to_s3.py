import json
import table_schema
from datetime import datetime
from util import os
from aws_hook import AwsHook
from sonder_snowflake import SonderSnowflake

s3_bucket = 'sonder-datalake-prod'

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='rategain')

aws_creds = AwsHook().get_credentials(region_name='us-east-1')

def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

def unload_csv_to_s3(table_schema,
                 aws_key_id=aws_creds[0],
                 aws_secret_key=aws_creds[1],
                 aws_session_token=aws_creds[2]):
    database = table_schema['database']
    schema = table_schema['schema']
    tablename = table_schema['tablename']
    column_txt = [c for c in table_schema['columns']]
    columns = [col[0] for col in column_txt]
    columns_str = ",".join(columns)
    execution_ts = str(datetime.now().timestamp())
    execution_date = datetime.now().strftime("%Y-%m-%d")
    select_query = "select " + columns_str + " from " + database + "." + schema + "." + tablename

    s3_key = "{}/{}_{}_{}.csv.gz".format(s3_path,
                                         tablename,
                                         execution_date,
                                         execution_ts)
    unload_query = """
        copy into 's3://{s3_key}'
        from (
            {select_query}
            )
        credentials=(aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
        file_format = (
          TYPE ='csv'
          COMPRESSION='GZIP'
          ESCAPE_UNENCLOSED_FIELD = NONE
          ESCAPE = NONE
          FIELD_OPTIONALLY_ENCLOSED_BY = '"'
          FIELD_DELIMITER =","
          ENCODING='UTF-8'
        )
        single=true
        overwrite=true;
    """.format(s3_key=s3_key,
               select_query=select_query,
               aws_key_id=aws_key_id,
               aws_secret_key=aws_secret_key,
               aws_session_token=aws_session_token)
    print(unload_query)
    print("executing unload query...")
    DWH.execute(unload_query)
    print("completed unload query execution.." )

table_to_sync = [
    {
        'dwh_table': 'rategain.rategain_city_mapping',
        'ref_folder': 'rategain_city_mapping',
        'schema': 'schemas/rategain_city_mapping.json'
    },
    {
        'dwh_table': 'rategain.hotellist_neighborhood',
        'ref_folder': 'rategain_hotellist_neighborhood',
        'schema': 'schemas/hotellist_neighborhood.json'
    }
]

for entry in table_to_sync:
    execution_date = datetime.now().strftime("%Y-%m-%d")
    s3_folder_ref = execution_date + '/' + entry['ref_folder']
    s3_path = s3_bucket + '/rm_platform_db_sync/' + s3_folder_ref
    print("Working on S3 location: s3://" + s3_path)
    namespace, table = entry['dwh_table'].split('.')
    schema_path = entry['schema']

    print("Working on schema: ")
    print(namespace)
    print("Working on table: ")
    print(table)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    #print(dir_path)
    schema_json = json.loads(read_file(dir_path, schema_path))
    unload_csv_to_s3(schema_json)