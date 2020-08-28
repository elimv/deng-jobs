from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.aws.s3_hook import S3Hook
from dengbase.aws.aws_hook import AwsHook
from datetime import datetime
from dengbase.util import os, Util, sys

aws_creds = AwsHook().get_credentials(region_name='us-east-1')
s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()

TABLE_QUERY = " select table_name from {}.information_schema.tables where table_catalog = '{}' and table_schema = '{}' "
VIEW_QUERY = " select table_catalog, table_schema, table_name from prod_repl_dev.information_schema.views "

S3_BUCKET = "sonder-datalake-prod"
S3_FOLDER = "snowflake_archive"

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='airdna')

def _unload_query_to_s3(query,
                        s3_key,
                        aws_key_id=aws_creds[0],
                        aws_secret_key=aws_creds[1],
                        aws_session_token=aws_creds[2]):
    unload_query = '''
    COPY INTO 's3://{s3_key}'
    FROM ({query})
    CREDENTIALS = (aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
    FILE_FORMAT =
            (TYPE = CSV
             ESCAPE_UNENCLOSED_FIELD = NONE
             FIELD_OPTIONALLY_ENCLOSED_BY = '\\042'
             FIELD_DELIMITER = '|')
    OVERWRITE = TRUE
    MAX_FILE_SIZE = 10000000
    HEADER = TRUE;
    '''.format(s3_key=s3_key,
               query=query,
               aws_key_id=aws_key_id,
               aws_secret_key=aws_secret_key,
               aws_session_token=aws_session_token)
    LOG.info("Executing Snowflake query unload to s3...")
    LOG.info(unload_query)
    DWH.execute(unload_query)
    LOG.info("Unload to S3 complete: s3://" + s3_key)

def _db_schema_input():
    db_name = input("Enter Snowflake Database name (no additional spaces): ")
    schema_name = input("Enter Snowflake Schema name (no additional spaces): ")
    print("database name is " + db_name)
    print("schema name is " + schema_name)
    db_schema = db_name + "." + schema_name
    folder_path = db_name + "/" + execution_date + "/" + schema_name + "/"
    res = DWH.ret_query(TABLE_QUERY.format(db_name, db_name, schema_name))
    print("Executing..." + TABLE_QUERY.format(db_name, db_name, schema_name))

    print(len(res))
    print(type(res))

    print(res[1])
    print(type(res[1]))

    #TO-DO: --add views

    for item in res:
        table = item['TABLE_NAME']
        db_schema_table = db_schema + "." + table
        print('Working on Table: ' + table)
        select_sql = " select * from {} "
        query_extract = select_sql.format(db_schema_table)
        print("Executing... " + query_extract)
        s3_folder = S3_BUCKET + "/" + S3_FOLDER + "/"
        file_name = db_schema_table + "_" + str(execution_timestamp)
        s3_file_key = s3_folder + folder_path + db_schema_table + "/" + file_name
        _unload_query_to_s3(query=query_extract,
                            s3_key=s3_file_key)





_db_schema_input()
