from postgres_hook import PostgresHook
from s3_hook import S3Hook
from util import os, Util, sys
from datetime import datetime
from os import listdir
from os.path import isfile, join, exists
import fnmatch

s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
FLATBOOK_RDS_HOST_PROD = "flatbook-production-0-replica.cuvrzqaoldzk.us-east-1.rds.amazonaws.com"
FLATBOOK_RDS_PORT = "5432"
FLATBOOK_RDS_USER_PROD = "u3t22lq1n63h1n"
FLATBOOK_RDS_PASSWORD_PROD = "p72270fbeacc19cf2565a6e94ff6c503d697f132b5d0fc0f4cf9b6675c6bf159a"
FLATBOOK_RDS_DB_PROD = "***REMOVED***"
RMP_RDS_HOST_STAGING = "sonder-pricing-staging.c9kcyfjaks9s.us-east-1.rds.amazonaws.com"
RMP_RDS_PORT = "5432"
RMP_RDS_USER_STAGING = "sonder_pricing_data_job"
RMP_RDS_PASSWORD_STAGING = "s3curit4zMyth"
RMP_RDS_DB_STAGING = "sonder_pricing_staging"
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET = "sonder-datalake-dev"
S3_FOLDER = "rm_platform_sync_rds_flatbook"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
COPY_TO_SQL = "COPY ({}) TO STDOUT DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = "insert into {} select * from {}"

RMP = PostgresHook(login=RMP_RDS_USER_STAGING,
                   password=RMP_RDS_PASSWORD_STAGING,
                   host=RMP_RDS_HOST_STAGING,
                   port=RMP_RDS_PORT,
                   schema=RMP_RDS_DB_STAGING)

FLTBK = PostgresHook(login=FLATBOOK_RDS_USER_PROD,
                     password=FLATBOOK_RDS_PASSWORD_PROD,
                     host=FLATBOOK_RDS_HOST_PROD,
                     port=FLATBOOK_RDS_PORT,
                     schema=FLATBOOK_RDS_DB_PROD)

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
    if exists(dir) == True:
        files = [f for f in listdir(dir) if isfile(join(dir, f))]
        unique_files = list(set(files))
        for file_ in unique_files:
            if fnmatch.fnmatch(file_, "*.csv"):
                LOG.info("Loading " + file_ + " to S3 location s3://" + s3_loc)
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

def _query_rds_write_to_s3(query, s3_location):
    dir_path = os.path.dirname(os.path.realpath(__file__))
    file_name = s3_location.split("/")[-1]
    file_path = dir_path + '/' + file_name
    s3_path = s3_location.split("/")[0] + '/' + s3_location.split("/")[1] + '/' + s3_location.split("/")[2] + '/' + s3_location.split("/")[3]
    LOG.info("Executing query...")
    print(query)
    FLTBK.copy_expert(sql=COPY_TO_SQL.format(query), filename=file_path)
    LOG.info("CSV output generated as: " + file_path)
    _load_file_to_s3(dir=dir_path, s3_loc=s3_path)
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
    RMP.execute(TRUNCATE_SQL.format(staging_table))
    RMP.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    RMP.copy_expert(sql=COPY_FROM_SQL.format(staging_table), filename=file_path)
    LOG.info("Completed copy of " + file_path + " to RDS staging table: " + staging_table)
    #RMP.execute(TRUNCATE_SQL.format(target_table))
    RMP.execute("commit;")
    #LOG.info("Truncated RDS target table: " + target_table)
    RMP.execute(INSERT_SQL.format(target_table, staging_table))
    RMP.execute("commit;")
    LOG.info("Inserted records from RDS staging table: " + staging_table + " to RDS target table: " + target_table)
    RMP.execute(TRUNCATE_SQL.format(staging_table))
    RMP.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    _delete_local_file(path_to_file=file_path)

rds_table_sync = [
    {
        'rds_flatbook': 'public.units',
        'ref_folder': 'flatbook_units',
        'extract_sql': 'flatbook_rds_sql/flatbook_units.sql',
        'rds_rmp': 'flatbook.units'
    },
    {
        'rds_flatbook': 'public.cities',
        'ref_folder': 'flatbook_cities',
        'extract_sql': 'flatbook_rds_sql/flatbook_cities.sql',
        'rds_rmp': 'flatbook.cities'
    },
    {
        'rds_flatbook': 'public.currency_exchange_rates',
        'ref_folder': 'flatbook_currency_exchange_rates',
        'extract_sql': 'flatbook_rds_sql/flatbook_currency_exchange_rates.sql',
        'rds_rmp': 'flatbook.currency_exchange_rates'
    },
    {
        'rds_flatbook': 'public.inquiries',
        'ref_folder': 'flatbook_inquiries',
        'extract_sql': 'flatbook_rds_sql/flatbook_inquiries.sql',
        'rds_rmp': 'flatbook.inquiries'
    },
    {
        'rds_flatbook': 'public.buildings',
        'ref_folder': 'flatbook_buildings',
        'extract_sql': 'flatbook_rds_sql/flatbook_buildings.sql',
        'rds_rmp': 'flatbook.buildings'
    },
    {
        'rds_flatbook': 'public.date_pricings',
        'ref_folder': 'flatbook_date_pricings',
        'extract_sql': 'flatbook_rds_sql/flatbook_date_pricings.sql',
        'rds_rmp': 'flatbook.date_pricings'
    },
    {
        'rds_flatbook': 'public.lease_inquiries',
        'ref_folder': 'flatbook_lease_inquiries',
        'extract_sql': 'flatbook_rds_sql/flatbook_lease_inquiries.sql',
        'rds_rmp': 'flatbook.lease_inquiries'
    },
    {
        'rds_flatbook': 'public.internal_holds',
        'ref_folder': 'flatbook_internal_holds',
        'extract_sql': 'flatbook_rds_sql/flatbook_internal_holds.sql',
        'rds_rmp': 'flatbook.internal_holds'
    }
]

execution_date = datetime.now().strftime("%Y-%m-%d")
LOG.info("Starting sync of RDS Flatbook tables to RDS RM-Platform, Date: " + execution_date)
for entry in rds_table_sync:
    s3_folder_ref = execution_date + '/' + entry['ref_folder']
    s3_path = S3_BUCKET + '/' + S3_FOLDER + '/' + s3_folder_ref
    namespace, table = entry['rds_flatbook'].split('.')
    query_path = entry['extract_sql']
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_extract = _read_file(dir_path, query_path)
    file_name = 'flatbook' + '_' + table + '_' + execution_date + '.csv'
    file_path = dir_path + '/' + file_name
    s3_file_key = s3_path + '/' + file_name
    staging_tablespace = RMP_STAGING_SCHEMA + '.' + table
    target_tablespace = entry['rds_rmp']

    LOG.info("Working on Flatbook table: " + table)
    LOG.info("RDS Flatbook schema-table: " + entry['rds_flatbook'])
    _query_rds_write_to_s3(query=query_extract, s3_location=s3_file_key)
    _load_s3_to_rds_postgres(s3_detail=s3_file_key,
                             staging_table=staging_tablespace,
                             target_table=target_tablespace)

LOG.info("All Done")
