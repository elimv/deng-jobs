from sonder_snowflake import SonderSnowflake
from datetime import datetime
from util import os, Util, sys
from postgres_hook import PostgresHook
from s3_hook import S3Hook
import fnmatch
from os import listdir
from os.path import isfile, join, exists
from aws_hook import AwsHook
import gzip
import shutil

aws_creds = AwsHook().get_credentials(region_name='us-east-1')

s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
RMP_RDS_HOST_STAGING = "sonder-pricing-staging.c9kcyfjaks9s.us-east-1.rds.amazonaws.com"
RMP_RDS_PORT = "5432"
RMP_RDS_USER_STAGING = "sonder_pricing_data_job"
RMP_RDS_PASSWORD_STAGING = "s3curit4zMyth"
RMP_RDS_DB_STAGING = "sonder_pricing_staging"
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET_DEV = "sonder-datalake-dev"
S3_FOLDER = "rm_platform_snowflake_to_rds"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = "insert into {} select * from {}"
execution_date = datetime.now().strftime("%Y-%m-%d")

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='rategain')

RMP_RDS = PostgresHook(login=RMP_RDS_USER_STAGING,
                       password=RMP_RDS_PASSWORD_STAGING,
                       host=RMP_RDS_HOST_STAGING,
                       port=RMP_RDS_PORT,
                       schema=RMP_RDS_DB_STAGING)

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

def _delete_local_file(path_to_file):
    if os.path.exists(path_to_file):
        os.remove(path_to_file)
    else:
        LOG.info("The file " + path_to_file + " doesn't exist...")
    LOG.info("Deleted " + path_to_file + " from local...")

def _decompress_gz_file(path_to_file):
    decompressed_file = path_to_file.split(".")[0] + "." + path_to_file.split(".")[1]
    with gzip.open(path_to_file, 'rb') as file_in:
        with open(decompressed_file, 'wb') as file_out:
            shutil.copyfileobj(file_in, file_out)
    LOG.info("Extracted " + decompressed_file + " from " + path_to_file)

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
    SINGLE = TRUE
    OVERWRITE = TRUE
    MAX_FILE_SIZE = 4900000000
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

def _load_s3_to_rds_postgres(s3_detail, staging_table, target_table):
    file_name = s3_detail.split("/")[-1]
    unzipped_file_name = file_name.split(".")[0] + "." + file_name.split(".")[1]
    file_path = os.path.dirname(os.path.realpath(file_name)) + '/' + file_name
    unzipped_file_path = os.path.dirname(os.path.realpath(file_name)) + '/' + unzipped_file_name
    LOG.info("Downloading from S3 location s3://" + s3_detail)
    s3_hook.download_file(bucket_name=s3_detail.split("/")[0],
                          key=s3_detail.split("/")[1] + '/' + s3_detail.split("/")[2] + '/' + s3_detail.split("/")[3] + '/' + file_name,
                          download_file=file_name)
    LOG.info("Completed download as: " + file_path)
    _decompress_gz_file(path_to_file=file_path)
    _delete_local_file(path_to_file=file_path)

    #RDS Postgres operations
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    RMP_RDS.copy_expert(sql=COPY_FROM_SQL.format(staging_table), filename=unzipped_file_path)
    LOG.info("Completed copy of " + unzipped_file_path + " to RDS staging table: " + staging_table)
    #RMP_RDS.execute(TRUNCATE_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    #LOG.info("Truncated RDS target table: " + target_table)
    RMP_RDS.execute(INSERT_SQL.format(target_table, staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Inserted records from RDS staging table: " + staging_table + " to RDS target table: " + target_table)
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    _delete_local_file(path_to_file=unzipped_file_path)

table_to_sync = [
    {
        'dwh_table': 'rategain.rategain_city_mapping',
        'ref_folder': 'rategain_city_mapping',
        'extract_sql': 'snowflake_sql/rategain_city_mapping.sql',
        'rds_target': 'rategain.rategain_city_mapping'
    },
    {
        'dwh_table': 'rategain.hotellist_neighborhood',
        'ref_folder': 'rategain_hotellist_neighborhood',
        'extract_sql': 'snowflake_sql/hotellist_neighborhood.sql',
        'rds_target': 'rategain.hotellist_neighborhood'
    },
    {
        'dwh_table': 'rategain.active_units_neighborhood',
        'ref_folder': 'rategain_active_units_neighborhood',
        'extract_sql': 'snowflake_sql/active_units_neighborhood.sql',
        'rds_target': 'rategain.active_units_neighborhood'
    },
    {
        'dwh_table': 'rategain.schedulerinfo',
        'ref_folder': 'rategain_schedulerinfo',
        'extract_sql': 'snowflake_sql/rategain_schedulerinfo.sql',
        'rds_target': 'rategain.schedulerinfo'
    },
    {
        'dwh_table': 'rategain.hotellist',
        'ref_folder': 'rategain_hotellist',
        'extract_sql': 'snowflake_sql/rategain_hotellist.sql',
        'rds_target': 'rategain.hotellist'
    },
    {
        'dwh_table': 'rategain.comparable_hotel_roomtype',
        'ref_folder': 'rategain_comparable_hotel_roomtype',
        'extract_sql': 'snowflake_sql/rategain_comparable_hotel_roomtype.sql',
        'rds_target': 'rategain.comparable_hotel_roomtype'
    },
    {
        'dwh_table': 'rategain.requestheader',
        'ref_folder': 'rategain_requestheader',
        'extract_sql': 'snowflake_sql/rategain_requestheader.sql',
        'rds_target': 'rategain.requestheader'
    },
    {
        'dwh_table': 'rm_platform.mega_neighborhood_rategain_hotel',
        'ref_folder': 'mega_neighborhood_rategain_hotel',
        'extract_sql': 'snowflake_sql/mega_neighborhood_rategain_hotel.sql',
        'rds_target': 'rategain.mega_neighborhood_rategain_hotel'
    },
    {
        'dwh_table': 'rm_platform.mega_neighborhood_flatbook_city',
        'ref_folder': 'mega_neighborhood_flatbook_city',
        'extract_sql': 'snowflake_sql/mega_neighborhood_flatbook_city.sql',
        'rds_target': 'rategain.mega_neighborhood_flatbook_city'
    },
    {
        'dwh_table': 'dashboards.units_derived',
        'ref_folder': 'prod_repl_dashboards_units_derived',
        'extract_sql': 'snowflake_sql/prod_repl_dashboards_units_derived.sql',
        'rds_target': 'flatbook.units_derived'
    }
]



for entry in table_to_sync:
    LOG.info("Starting sync of Snowflake table  " + entry['dwh_table'] + " to RDS RM-Platform, Date: " + execution_date)
    s3_folder_ref = execution_date + '/' + entry['ref_folder']
    s3_path = S3_BUCKET_DEV + '/' + S3_FOLDER + '/' + s3_folder_ref
    namespace, table = entry['dwh_table'].split('.')
    query_path = entry['extract_sql']
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_extract = _read_file(dir_path, query_path)
    file_name = namespace + '_' + table + '_' + execution_date + '.csv.gz'
    staging_tablespace = RMP_STAGING_SCHEMA + '.' + table
    target_tablespace = entry['rds_target']
    file_path = dir_path + '/' + file_name
    s3_file_key = s3_path + '/' + file_name

    LOG.info("Working on schema: " + namespace)
    LOG.info("Working on table: " + table)
    LOG.info("Working directory: " + dir_path)
    _unload_query_to_s3(query=query_extract,
                        s3_key=s3_file_key)
    _load_s3_to_rds_postgres(s3_detail=s3_file_key,
                             staging_table=staging_tablespace,
                             target_table=target_tablespace)

LOG.info("All Done")