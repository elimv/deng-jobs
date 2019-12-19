import os, argparse, time, datetime, hashlib
import json
import logging
import table_schema
from s3_hook import S3Hook
from base import Base
from util import Util
from glue import Glue
from s3 import S3
from sonder_snowflake import SonderSnowflake
import pandas as pd
import snowflake.connector


s3_connection = S3Hook()
DWH = snowflake.connector.connect(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='SYSADMIN',
                      database='prod_repl',
                      schema='flatbook_test'
                      )  

#Get Flatbook_Public Table Names

DWH.cursor().execute("""
	DROP TABLE IF EXISTS prod_repl.flatbook_test.table_names;""")

DWH.cursor().execute("""
	SHOW TABLES in prod_repl.flatbook_public;""")

DWH.cursor().execute(""" 
	CREATE TEMP TABLE prod_repl.flatbook_test.table_names as select "name" from table(result_scan(last_query_id()));""")

table_query = """SELECT * FROM prod_repl.flatbook_test.table_names;"""

table_names = pd.read_sql_query(table_query, DWH)

##Create Flatbook Tables from Flatbook_Public Tables
'''
for index, row in table_names.iterrows():
	table = row['name']

	if table != 'FIVETRAN_AUDIT':

		DWH.cursor().execute("""desc table prod_repl.flatbook_public.{0}""".format(table))
	
		##Changing timestamp_tz to timestamp_ntz
	
		columns = pd.read_sql_query("""select "name" ,case when "type" = 'TIMESTAMP_TZ(9)' then 'TIMESTAMP' else "type" end as type from table(result_scan(last_query_id()))""", DWH)
		
		column_set = [row['name']+' '+row['TYPE'] for index, row in columns.iterrows()]
	
		keys = ('dwh_table', 'column')
		values = [table, column_set]
		table_schema = dict(zip(keys, values)) 
	
		i=1
		column_string1=''
		while i < len(table_schema['column']):
			column_string1+=(', '+table_schema['column'][i])
			i = i + 1
		column_string='({first}'.format(first=table_schema['column'][0])+column_string1+')'

#Running Create Table statement with modified column types
		print('creating table {0}'.format(table))		
		DWH.cursor().execute("""create table if not exists
			prod_repl.flatbook_test.{tablename} {column_string}
    	    stage_copy_options = (SIZE_LIMIT = 4900000000
    	    ON_ERROR = CONTINUE) 
			""".format(tablename=table,
				column_string=column_string))


###############################    Create CSV's in S3     #####################################
'''
#Loop through table names to create a dictionary with paired table names and s3 file keys
keys = ('dwh_table', 'files')
values = [(row['name'], row['name']) for index, row in table_names.iterrows() if row['name'] != 'FIVETRAN_AUDIT']
EXECUTION_TASKS = [dict(zip(keys, v)) for v in values]

#Loop through Dictionary to copy flatbook_public data into S3 as CSVs

BUCKET_NAME = 'flatbookstaging-test'
FILE_KEY = "staging_data"

for task in EXECUTION_TASKS:
	s3_key = 's3://{BUCKET_NAME}/{FILE_KEY}/'.format(BUCKET_NAME=BUCKET_NAME, FILE_KEY=FILE_KEY)+task['files']+'.csv.gz'
	select_query = """select * from prod_repl.flatbook_public."""+task['dwh_table']+""" where _fivetran_deleted = FALSE and _fivetran_synced > (select coalesce(max(_fivetran_synced::timestamp_ntz),'1900-01-01') from prod_repl.flatbook_test."""+task['dwh_table']+""")""" 
	print('adding file to S3 {0}'.format(task['dwh_table']))
	DWH.cursor().execute( """
            copy into {s3_key}
            from (
                {select_query}
            )
            credentials=(aws_key_id=\'{aws_key_id}\' aws_secret_key=\'{aws_secret_key}\' aws_token=\'{aws_session_token}\')
            file_format = (
              TYPE = CSV
              FIELD_DELIMITER =","
              TIMESTAMP_FORMAT='YYYY-MM-DD HH24:MI:SS.FF3'
              BINARY_FORMAT=UTF8
              COMPRESSION=GZIP
              FIELD_OPTIONALLY_ENCLOSED_BY = '0x27'
              NULL_IF = ('\\N', 'NULL', 'NUL', '', '\116'))  
            max_file_size = 4900000000
            single=true
            overwrite=true
            ;""".format(s3_key=s3_key,
            	   select_query=select_query,
                   aws_key_id=os.environ['AWS_ACCESS_KEY_ID'],
                   aws_secret_key=os.environ['AWS_SECRET_ACCESS_KEY'],
                   aws_session_token=os.environ['AWS_SESSION_TOKEN'])) 


###############################    Copy data from S3 into Flatbook     #####################################
	table_schema = {'database':'prod_repl', 'schema':'flatbook_test', 'tablename':task['dwh_table']}
	s3_key=FILE_KEY+'/{0}'.format(task['files'])+'.csv.gz'
	#print(table_schema)
	print('adding s3 to flatbook_test {0}'.format(task['dwh_table']))
	DWH.cursor().execute("""
    copy into {database}.{schema}.{tablename}
    from 's3://{s3_bucket}/{s3_key}'
    credentials=(aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
    file_format=(
        TYPE ='csv'
        COMPRESSION={compression}
        FIELD_DELIMITER =','
        TIMESTAMP_FORMAT='YYYY-MM-DD HH24:MI:SS.FF3'
        FIELD_OPTIONALLY_ENCLOSED_BY = '0x27'
        NULL_IF = ('\\N', 'NULL', 'NUL', '', '\116') 
        TRIM_SPACE=True)
        PURGE = TRUE
    """.format(database=table_schema['database'],
               schema=table_schema['schema'],
               tablename=table_schema['tablename'],
               s3_key=s3_key,
               s3_bucket=BUCKET_NAME,
               aws_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
               aws_secret_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
               aws_session_token=os.getenv('AWS_SESSION_TOKEN'),
               compression='GZIP'))








