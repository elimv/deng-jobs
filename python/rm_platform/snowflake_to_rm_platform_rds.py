from sonder_snowflake import SonderSnowflake
from datetime import datetime
from util import os, Util, sys
from postgres_hook import PostgresHook
from s3_hook import S3Hook
import fnmatch
from os import listdir
from os.path import isfile, join, exists

s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
RMP_RDS_HOST_PROD = "sonder-pricing-production.cuvrzqaoldzk.us-east-1.rds.amazonaws.com"
RMP_RDS_PORT = "5432"
RMP_RDS_USER_PROD = "sonder_pricing_data_job"
RMP_RDS_PASSWORD_PROD = "s3curit4zMyth"
RMP_RDS_DB_PROD = "sonder_pricing_production"
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET_PROD = "sonder-datalake-prod"
S3_FOLDER = "rm_platform_snowflake_to_rds"
COPY_SQL = "copy {} from STDIN DELIMITER ',' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = "insert into {} select * from {}"

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='rategain')

RMP_RDS = PostgresHook(login=RMP_RDS_USER_PROD,
                       password=RMP_RDS_PASSWORD_PROD,
                       host=RMP_RDS_HOST_PROD,
                       port=RMP_RDS_PORT,
                       schema=RMP_RDS_DB_PROD)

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

def _load_file_to_s3(dir,s3_loc):
    if os.path.exists(dir) == True:
        files = [f for f in listdir(dir) if isfile(join(dir, f))]
        unique_files = list(set(files))
        for file_ in unique_files:
            if fnmatch.fnmatch(file_, "*.csv"):
                dir_file = dir + "/" + file_
                LOG.info("Working on generated file: " + dir_file)
                LOG.info("Working on S3 location s3://" + s3_loc + "/")
                s3_hook.load_file(dir_file,
                                  s3_loc.split("/")[1] + '/' + s3_loc.split("/")[2] + '/' + s3_loc.split("/")[3] + '/' + file_,
                                  bucket_name=s3_loc.split("/")[0],
                                  replace=True)
                LOG.info("Output file generated : " + dir_file + " loaded to S3 location s3://" + s3_loc + "/" + file_)
            else:
                continue
    else:
        LOG.info("Error: Directory path missing... DEBUG/FIX ASAP !!")

def _query_snowflake_write_to_s3(query,s3_location):
    LOG.info("Executing query for S3 upload...")
    DWH.output_to_csv(query, file_name)
    LOG.info("CSV generated as: " + file_path)
    LOG.info("Query executed: ")
    print(query_extract)
    _load_file_to_s3(dir=dir_path, s3_loc=s3_location)
    _delete_local_file(path_to_file=file_path)

def _load_s3_to_rds_postgres(s3_detail,staging_table,target_table):
    file_name = s3_detail.split("/")[-1]
    file_path = os.path.dirname(os.path.realpath(file_name)) + '/' + file_name
    LOG.info("Downloading from S3 location s3://" + s3_detail)
    s3_hook.download_file(bucket_name=s3_detail.split("/")[0],
                          key=s3_detail.split("/")[1] + '/' + s3_detail.split("/")[2] + '/' + s3_detail.split("/")[3] + '/' + file_name,
                          download_file=file_name)
    LOG.info("Completed download as: " + file_path)
    #RDS Postgres operations
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    RMP_RDS.copy_expert(sql=COPY_SQL.format(staging_table), filename=file_path)
    LOG.info("Completed copy of " + file_path + " to RDS staging table: " + staging_table)
    #RMP_RDS.execute(TRUNCATE_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    #LOG.info("Truncated RDS target table: " + target_table)
    RMP_RDS.execute(INSERT_SQL.format(target_table, staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Inserted records from RDS staging table: " + staging_table + " to RDS target table: " + target_table)
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)

    _delete_local_file(path_to_file=file_path)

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
    }
]

execution_date = datetime.now().strftime("%Y-%m-%d")
LOG.info("Starting sync of Rategain tables to RDS RM-Platform, Date: " + execution_date)
for entry in table_to_sync:
    s3_folder_ref = execution_date + '/' + entry['ref_folder']
    s3_path = S3_BUCKET_PROD + '/' + S3_FOLDER + '/' + s3_folder_ref
    namespace, table = entry['dwh_table'].split('.')
    query_path = entry['extract_sql']
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_extract = _read_file(dir_path, query_path)
    file_name = namespace + '_' + table + '_' + execution_date + '.csv'
    staging_tablespace = RMP_STAGING_SCHEMA + '.' + table
    target_tablespace = entry['rds_target']
    file_path = dir_path + '/' + file_name
    s3_file_key = s3_path + '/' + file_name

    LOG.info("Working on schema: ")
    LOG.info(namespace)
    LOG.info("Working on table: ")
    LOG.info(table)
    LOG.info("Working directory: ")
    LOG.info(dir_path)

    _query_snowflake_write_to_s3(query=query_extract,
                                 s3_location=s3_path)
    _load_s3_to_rds_postgres(s3_detail=s3_file_key,
                             staging_table=staging_tablespace,
                             target_table=target_tablespace)

LOG.info("all done")