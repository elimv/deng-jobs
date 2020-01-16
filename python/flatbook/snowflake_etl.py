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


aws_creds = AwsHook().get_credentials(region_name='us-east-1')
aws_key_id=aws_creds[0]
aws_secret_key=aws_creds[1]
aws_session_token=aws_creds[2]


s3_connection = S3()
DWH = SonderSnowflake(user=os.getenv('SNOWFLAKE_USER'),
                      password=os.getenv('SNOWFLAKE_PASSWORD'),
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='PROD_WRITEREAD',
                      database='prod_repl',
                      schema='flatbook'
                      )  

#Get Flatbook_Public Table Names

DWH.execute("""
	DROP TABLE IF EXISTS prod_repl.flatbook.table_names;""")

DWH.execute("""
	SHOW TABLES in prod_repl.flatbook_public;""")

DWH.execute(""" 
	CREATE TEMP TABLE prod_repl.flatbook.table_names as select "name" from table(result_scan(last_query_id()));""")

table_query = """SELECT * FROM prod_repl.flatbook.table_names;"""

table_names = DWH.query_to_df(table_query)

##Create Flatbook Tables from Flatbook_Public Tables

for index, row in table_names.iterrows():
	table = row['name']

	if table != 'FIVETRAN_AUDIT':

		DWH.execute("""desc table prod_repl.flatbook_public.{0}""".format(table))
	
		##Changing timestamp_tz to timestamp_ntz
	
		columns = DWH.query_to_df("""select "name" ,case when "type" = 'TIMESTAMP_TZ(9)' then 'TIMESTAMP' else "type" end as type from table(result_scan(last_query_id()))""")
		
		column_set = [row['name']+'" '+row['TYPE'] for index, row in columns.iterrows()]
	
		keys = ('dwh_table', 'column')
		values = [table, column_set]
		table_schema = dict(zip(keys, values)) 
	
		i=1
		column_string1=''
		while i < len(table_schema['column']):
			column_string1+=(', "'+table_schema['column'][i])
			i = i + 1
		column_string='("{first}'.format(first=table_schema['column'][0])+column_string1+')'

##Running Create Table statement with modified column types
		print('creating table {0}'.format(table))		
		DWH.execute("""create table if not exists
			prod_repl.flatbook.{tablename} {column_string}
    	    stage_copy_options = (SIZE_LIMIT = 4900000000
    	    ON_ERROR = CONTINUE) 
			""".format(tablename=table,
				column_string=column_string))

##Dropping tables with schema changes so they can be recreated with new schema
		DWH.execute("""desc table prod_repl.flatbook.{0}""".format(table))
  
		existing_columns = DWH.query_to_df("""select "name" from table(result_scan(last_query_id()))""")
		existing_column_set = [row['name'] for index, row in columns.iterrows()]

		if len(existing_column_set) != len(table_schema['column']):
			DWH.execute("""drop table prod_repl.flatbook.{tablename};""".format(tablename=table)) 
			DWH.execute("""create table if not exists
			prod_repl.flatbook.{tablename} {column_string}
    	    stage_copy_options = (SIZE_LIMIT = 4900000000
    	    ON_ERROR = CONTINUE)""".format(tablename=table,
					column_string=column_string))


###############################    Create CSV's in S3     #####################################

#Loop through table names and select most recent data since last job run (incremental load)

		BUCKET_NAME = 'flatbookstaging-test'
		FILE_KEY = "staging_data"
		s3_key = 's3://{BUCKET_NAME}/{FILE_KEY}/'.format(BUCKET_NAME=BUCKET_NAME, FILE_KEY=FILE_KEY)+table+'.csv.gz'
		
		select_query = """select * from prod_repl.flatbook_public.{table} where _fivetran_deleted = FALSE and {ID} in (select A.{ID} from flatbook_public.{table} A left join flatbook.{table} B on A.{ID} = B.{ID} where B.{ID} is null)""".format(ID=columns['name'][0], table = table) 
		
		print('adding file to S3 {0}'.format(table))
		DWH.execute( """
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
                   aws_key_id=aws_key_id,
                   aws_secret_key=aws_secret_key,
                   aws_session_token=aws_session_token)) 


###############################    Copy data from S3 into Flatbook     #####################################
		table_schema = {'database':'prod_repl', 'schema':'flatbook', 'tablename':table}
		s3_key=FILE_KEY+'/{0}'.format(table)+'.csv.gz'
		#print(table_schema)
		print('adding s3 to flatbook {0}'.format(table))
		DWH.execute("""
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
    	           aws_key_id=aws_key_id,
    	           aws_secret_key=aws_secret_key,
    	           aws_session_token=aws_session_token,
    	           compression='GZIP'))
################### Remove Deleted Data ###################################

		delete_query = """delete from prod_repl.flatbook.{table} where {ID} in (select {ID} from flatbook_public.{table} where _fivetran_deleted = TRUE)""".format(ID=columns['name'][0], table = table) 		

		print('removing deleted rows {0}'.format(table))
		DWH.execute("""{delete_query}""".format(delete_query=delete_query))

################### Add Grants ############################################
DWH.execute("""
	grant select on all tables in schema prod_repl.flatbook to role bi_team;
	  """)
DWH.execute("""
	grant select on all tables in schema prod_repl.flatbook to role metabase_readonly;
	  """)
DWH.execute("""
	grant select on all tables in schema prod_repl.flatbook to role prod_readonly;
	  """)
DWH.execute("""
	grant all on all tables in schema prod_repl.flatbook to role dwh_writeread;
	  """)
DWH.execute("""
	grant all on all tables in schema prod_repl.flatbook to role sysadmin;
	  """)
DWH.execute("""
	grant usage on schema prod_repl.flatbook to role bi_team;
	  """)
DWH.execute("""
	grant usage on schema prod_repl.flatbook to role metabase_readonly;
	  """)
DWH.execute("""
	grant usage on schema prod_repl.flatbook to role prod_readonly;
	  """)
DWH.execute("""
	grant all on schema prod_repl.flatbook to role dwh_writeread;
	  """)
DWH.execute("""
	grant all on schema prod_repl.flatbook to role sysadmin;
	  """)


