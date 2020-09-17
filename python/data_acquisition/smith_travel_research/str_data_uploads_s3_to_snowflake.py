'''
step 1: save to s3 as csv
step 2: change date (Line 131,132) in this file per #step-1
step 3: run command in local - populates STR_*_raw table
(export $(aws-vault exec sonder_common -- env | grep 'AWS'| xargs) && docker run -it -e CONFIG_ENV=dev -e SNOWFLAKE_USER={} -e 'SNOWFLAKE_PASSWORD={}' -e AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY -e AWS_SESSION_TOKEN=$AWS_SESSION_TOKEN -e S3_BUCKET={} -e DWH_DB={} -e RMP_DB={} -e PROD_REPL_DB={} -e DWH_DB={} deng-jobs:local /bin/bash -c "cd python/data_acquisition/str/ && python str_data_uploads_s3_to_snowflake.py && ls")
step 4: RAW to final - manually (< 5 mins)... ref doc
step 5: inform user.. it's done
Total steps: ~20-30 mins
'''

from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.aws.aws_hook import AwsHook
from dengbase.util import Util
from dengbase.aws.s3_hook import S3Hook
from datetime import datetime
import os
import json

s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
execution_date = str(datetime.now().strftime("%Y-%m-%d"))
dir_path = os.path.dirname(os.path.realpath(__file__))
aws_creds = AwsHook().get_credentials(region_name='us-east-1')
dwh_db = str(os.getenv('DWH_DB'))
S3_BUCKET = str(os.getenv('S3_BUCKET'))
S3_FOLDER_LVL00 = "STR_Ingestion"
S3_FOLDER_LVL01_1 = "input_files_"
S3_FOLDER_LVL01_2 = "_processed_"
S3_FOLDER_LVL02 = "{}_{}_{}"  # db.schema.table
DB_NAME = dwh_db
SCHEMA_NAME = "SMITH_TRAVEL_RESEARCH"
TABLE_COUNT_SQL = "SELECT COUNT(*) AS RC FROM {}"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {}"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {}"

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=dwh_db,
                      schema=SCHEMA_NAME)


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def _mark_file_as_processed_in_s3(source_bucket_key,
                                  destination_bucket_keys,
                                  source_bucket_name=None,
                                  destination_bucket_name=None,
                                  source_version_id=None):
    if not isinstance(destination_bucket_keys, list):
        destination_bucket_keys = [destination_bucket_keys]
    for destination_bucket_key in destination_bucket_keys:
        LOG.info("Working on source_key: s3://{}/{} and destination_key: s3://{}/{}".format(
            source_bucket_name, source_bucket_key, destination_bucket_name,
            destination_bucket_key))
        response = s3_hook.copy_object(source_bucket_key,
                                       destination_bucket_key,
                                       source_bucket_name,
                                       destination_bucket_name)
        if response['ResponseMetadata']['HTTPStatusCode'] != 200:
            LOG.info("Error in s3 copy... fix/debug... ")
        else:
            LOG.info("Copied s3://{}/{} to s3://{}/{}".format(source_bucket_name,
                                                              source_bucket_key,
                                                              destination_bucket_name,
                                                              destination_bucket_key))
    response = s3_hook.delete_objects(source_bucket_name,
                                      source_bucket_key)
    LOG.info("Deleted source_key: s3://{}/{}".format(source_bucket_name, source_bucket_key))
    return response


def _validate_csv_raw_data(input_tbl):
    LOG.info("raw table check for row counts")
    LOG.info("raw table check formats snapshot date, commas in city names")
    LOG.info("check query if records to transform i.e. compare snapshot dates in raw vs final")
    return True


def _raw_str_table_to_final_str_table(input_tbl):
    input_tbl_nm = DB_NAME + "." + SCHEMA_NAME + "." + str(input_tbl).upper()
    final_tbl = str(input_tbl_nm)
    raw_tbl = final_tbl + '_raw'
    backup_tbl = final_tbl + '_backup'
    staging_tbl = final_tbl + '_staging'
    check_raw_data_table = _validate_csv_raw_data(input_tbl)
    if check_raw_data_table == True:
        truncate_backup_table_sql = TRUNCATE_TABLE_SQL.format(backup_tbl)
        LOG.info("taking... backup...")
        LOG.info("executing...  %s", truncate_backup_table_sql)
        #DWH.execute(truncate_backup_table_sql)
        LOG.info("backup table truncated... " + backup_tbl)
        insert_backup_from_final_sql = INSERT_TABLE_SQL.format(backup_tbl, final_tbl)
        LOG.info("inserting... into backup table from..." + final_tbl)
        LOG.info("executing... %s", insert_backup_from_final_sql)
        #DWH.execute(insert_backup_from_final_sql)
        LOG.info("backup taken... ")

        truncate_staging_table_sql = TRUNCATE_TABLE_SQL.format(staging_tbl)
        LOG.info("truncating... staging table")
        LOG.info("executing...  %s", truncate_staging_table_sql)
        #DWH.execute(truncate_staging_table_sql)
        LOG.info("staging table truncated... " + staging_tbl)

        LOG.info("insert from raw to staging i.e. transform and cleanup... i.e. " + raw_tbl + " to staging ... " + staging_tbl)
        LOG.info("load transform to staging") #TO-DO

        insert_final_from_staging = INSERT_TABLE_SQL.format(final_tbl, staging_tbl)
        LOG.info("loading... staging to final... ")
        LOG.info("executing... %s", insert_final_from_staging)
        #DWH.execute(insert_final_from_staging)
        LOG.info("final table updated... " + final_tbl + "date: " + execution_date)

        LOG.info("D-Eng Tracker Updated") #TO-DO
    else:
        LOG.info("Raw Data upload isn't valid for update... " + execution_date)


def _csv_from_s3_to_snowflake(input_tbl):
    input_table_raw = str(input_tbl) + "_raw"
    input_tbl_nm = DB_NAME + "." + SCHEMA_NAME + "." + str(input_table_raw).upper()
    final_tbl = str(input_tbl_nm)
    staging_tbl = final_tbl + "_STAGING"
    schema_path = "schema/" + str(input_table_raw).lower() + ".json"
    schema = json.loads(_read_file(dir_path, schema_path))  # type dict
    schema['database'] = DB_NAME
    s3_folder_input_file = S3_FOLDER_LVL00 + '/' + S3_FOLDER_LVL02.format(DB_NAME.lower(), SCHEMA_NAME.lower(), input_table_raw) + '/' + S3_FOLDER_LVL01_1 + '/' + 'sonder_wkly_20200823.csv'
    s3_folder_processed_ = S3_FOLDER_LVL00 + '/' + S3_FOLDER_LVL02.format(DB_NAME.lower(), SCHEMA_NAME.lower(), input_table_raw) + '/' + S3_FOLDER_LVL01_2 + '/' + 'sonder_wkly_20200823.csv'
    truncate_raw_staging_table_sql = TRUNCATE_TABLE_SQL.format(staging_tbl)
    truncate_raw_final_table_sql = TRUNCATE_TABLE_SQL.format(final_tbl)
    LOG.info("truncating... staging table... ")
    LOG.info("executing...  %s", truncate_raw_staging_table_sql)
    DWH.execute(truncate_raw_staging_table_sql)
    LOG.info("truncating... raw final table... ")
    LOG.info("executing...  %s", truncate_raw_final_table_sql)
    DWH.execute(truncate_raw_final_table_sql)
    LOG.info("loading csv from s3... s3://" + S3_BUCKET + '/' + s3_folder_input_file)
    DWH.load_csv_from_s3(table_schema=schema,
                         s3_bucket=S3_BUCKET,
                         s3_key=s3_folder_input_file,
                         aws_key_id=aws_creds[0],
                         aws_secret_key=aws_creds[1],
                         aws_session_token=aws_creds[2],
                         compression='NONE')
    LOG.info("staging table loaded... " + staging_tbl)
    insert_final_from_staging_raw_sql = INSERT_TABLE_SQL.format(final_tbl, staging_tbl)
    LOG.info("updating final table... " + final_tbl + " ...using staging... " + staging_tbl)
    LOG.info("executing...  %s", insert_final_from_staging_raw_sql)
    DWH.execute(insert_final_from_staging_raw_sql)
    LOG.info("final raw table updated... " + final_tbl)
    _mark_file_as_processed_in_s3(source_bucket_key=s3_folder_input_file,
                                  destination_bucket_keys=s3_folder_processed_,
                                  source_bucket_name=S3_BUCKET,
                                  destination_bucket_name=S3_BUCKET)


table_name = [
    {
        'table_nm': 'hotel_market_daily',
        'load_col': 'snapshot_date'
    }
]


def main():
    for entry in table_name:
        input_table_name = entry['table_nm'].upper()
        dates_loaded = entry['load_col'].upper()
        _csv_from_s3_to_snowflake(input_tbl=input_table_name.lower())
        LOG.info("csv uploaded to raw table... " + DB_NAME + "." + SCHEMA_NAME + "." + input_table_name + "_RAW")
    LOG.info("All Done ;-) ")


if __name__ == '__main__':
    main()
