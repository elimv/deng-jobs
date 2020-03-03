import os, argparse, time, datetime, hashlib
import json
import logging
import table_schema
from base import Base
from util import Util
from s3_hook import S3Hook
from s3 import S3
from aws_hook import AwsHook
from sonder_snowflake import SonderSnowflake

LOG = Util.get_logger(__name__)

AWS_CREDS = AwsHook().get_credentials(region_name='us-east-1')
'''AWS_KEY_ID=aws_creds[0]
AWS_SECRET_KEY=aws_creds[1]
AWS_SESSION_TOKEN=aws_creds[2]'''
BUCKET_NAME = 'flatbookstaging-test'
FILE_KEY = "staging_data"
SELECT_ROLES=['bi_team', 'metabase_readonly', 'prod_readonly']
All_PERMS_ROLES=['prod_writeread','dwh_writeread','sysadmin']
FILE_FORMAT = """TYPE = CSV
            FIELD_DELIMITER =","
            TIMESTAMP_FORMAT='YYYY-MM-DD HH24:MI:SS.FF3'
            BINARY_FORMAT='UTF-8'
            FIELD_OPTIONALLY_ENCLOSED_BY = '0x27'
            NULL_IF = ('\\N', 'NULL', 'NUL', '', '\116')"""

S3_CONNECTION = S3()
DWH = SonderSnowflake(user=os.getenv('SNOWFLAKE_USER'),
                      password=os.getenv('SNOWFLAKE_PASSWORD'),
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='PROD_WRITEREAD',
                      database='prod_repl',
                      schema='flatbook_test'
                      )

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    LOG.info(output)
    return output

#Get Flatbook_Public Table Names in order to create flatbook tables like those in Flatbook_Public
def list_flatbook_tables():
  list_tables_query="SHOW TABLES in prod_repl.flatbook_public;"
  DWH.execute(list_tables_query)
  
  create_temp_table_query="""CREATE OR REPLACE TEMP TABLE prod_repl.flatbook_test.table_names 
                              as select "name" from table(result_scan(last_query_id())) 
                              where "name"<>'FIVETRAN_AUDIT';""" 
  DWH.execute(create_temp_table_query)

  df_query = "SELECT * FROM prod_repl.flatbook_test.table_names;"
  table_df=DWH.query_to_df(df_query)
  return table_df 

TABLE_DF = list_flatbook_tables()

#run create table statements    
def create_flatbook_tables():  
  for index, row in TABLE_DF.iterrows():
    table = row['name']
    create_sql="create table if not exists prod_repl.flatbook_test.{table} like flatbook_public.{table}".format(table=table)
    DWH.execute(create_sql)
    LOG.info('creating table {0}'.format(table))

#create dataframe with column names for each table in order to use table ID's in incremental logic
def update_schema():
  for index, row in TABLE_DF.iterrows():
    table = row['name']

    source_table_sql="desc table prod_repl.flatbook_public.{0}".format(table)
    DWH.execute(source_table_sql)
    source_column_sql="""select "name" from table(result_scan(last_query_id()))"""
    source_columns = DWH.query_to_df(source_column_sql)
    source_column_set = [row['name'] for index, row in source_columns.iterrows()]

    target_table_sql="desc table prod_repl.flatbook_test.{0}".format(table)
    DWH.execute(target_table_sql)
    target_column_sql="""select "name" from table(result_scan(last_query_id()))"""
    target_columns = DWH.query_to_df(target_column_sql)
    target_column_set = [row['name'] for index, row in target_columns.iterrows()]
    

    if len(source_column_set) != len(target_column_set):
      LOG.info('recreating table {0}'.format(table))
      "drop table prod_repl.flatbook_test.{table}".format(table=table)
      "create table prod_repl.flatbook_test.{table} like flatbook_public.{table}".format(table=table)

def get_column_names():
   for index, row in TABLE_DF.iterrows():
    table = row['name']

    table_sql="desc table prod_repl.flatbook_public.{0}".format(table)
    DWH.execute(table_sql)
    column_sql="""select "name" from table(result_scan(last_query_id()))"""
    columns = DWH.query_to_df(column_sql)
    column_set = [row['name'] for index, row in columns.iterrows()]
    return column_set

#Loop through table names and delete data that has been removed from source since last job
def delete_old_records():
  for index, row in TABLE_DF.iterrows():
    table = row['name']
    COLUMN_DF = get_column_names()
    delete_query = "delete from prod_repl.flatbook_test.{table} where {ID} in (select {ID} from flatbook_public.{table} where _fivetran_deleted = TRUE)".format(ID=COLUMN_DF['name'][0], table = table)
    LOG.info('removing deleted rows {0}'.format(table))
    DWH.execute(delete_query)

#Loop through table names and select most recent data since last job run (incremental load)
def copy_data_from_snowflake_to_s3():
  for index, row in TABLE_DF.iterrows():
    table = row['name']
    COLUMN_DF = get_column_names()
    S3_KEY = 's3://{BUCKET_NAME}/{FILE_KEY}/'.format(BUCKET_NAME=BUCKET_NAME, FILE_KEY=FILE_KEY)+table+'.csv.gz'
    select_query = """select * from prod_repl.flatbook_public.{table} 
                    where _fivetran_deleted = FALSE 
                    and {ID} in 
                    (select A.{ID} from flatbook_public.{table} A 
                    left join flatbook_test.{table} B on A.{ID} = B.{ID} 
                    where B.{ID} is null)""".format(ID=COLUMN_DF['name'][0], table = table)
    LOG.info('adding file to S3 {0}'.format(table))
    
    #DWH.execute(copy_to_s3)
    DWH.execute( """
          copy into {s3_key}
          from (
              {select_query}
          )
          credentials=(aws_key_id=\'{aws_key_id}\' aws_secret_key=\'{aws_secret_key}\' aws_token=\'{aws_session_token}\')
          file_format = ({file_format}
                          COMPRESSION='GZIP')  
          max_file_size = 4900000000
          single=true
          overwrite=true
          ;""".format(s3_key=S3_KEY,
               select_query=select_query,
               aws_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
               aws_secret_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
               aws_session_token=os.getenv('AWS_SESSION_TOKEN'),
                 file_format=FILE_FORMAT)) 

#copy data from s3 into flatbook
def copy_data_from_s3_to_flatbook():
  for index, row in TABLE_DF.iterrows():
    table = row['name']
    S3_KEY = 's3://{BUCKET_NAME}/{FILE_KEY}/'.format(BUCKET_NAME=BUCKET_NAME, FILE_KEY=FILE_KEY)+table+'.csv.gz'
    table_schema = {'database':'prod_repl', 'schema':'flatbook', 'tablename':table}
    #LOG.info(table_schema)
    LOG.info('adding s3 to flatbook {0}'.format(table))
    DWH.load_csv_from_s3(table_schema=table_schema,
                         s3_bucket=BUCKET_NAME,
                         s3_key=S3_KEY,
                         compression='GZIP',
                         file_format=FILE_FORMAT,
                         addl_file_format="""SKIP_HEADER=1
                                            TRIM_SPACE=TRUE""")

#grant permissions on tables after updates are complete
def grant_permissions():
  LOG.info('Granting Permissions')
  [DWH.execute("grant select on all tables in schema prod_repl.flatbook to role {0}};".format(role)) for role in SELECT_ROLES]
  [DWH.execute("grant all on all tables in schema prod_repl.flatbook to role {0};".format(role)) for role in ALL_PERMS_ROLES]
  [DWH.execute("grant usage on schema prod_repl.flatbook to role {0};".format(role)) for role in SELECT_ROLES]
  [DWH.execute("grant all on schema prod_repl.flatbook to role {0};".format(role)) for role in ALL_PERMS_ROLES]

#run main function
def main():
  create_flatbook_tables()
  update_schema()
  copy_data_from_snowflake_to_s3()
  delete_old_records()
  copy_data_from_s3_to_flatbook()
  grant_permissions()

if __name__ == '__main__':
  main()
