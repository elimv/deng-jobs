import json
import fnmatch
import logging
import table_schema
from ssh_hook import SSHHook
from sftp_hook import SFTPHook
from util import os
from os import listdir
from os.path import isfile, join
from s3_hook import S3Hook
from sonder_snowflake import SonderSnowflake

demand360_bucket = 'sonder-datalake-prod'
remote_host = "sftp.travelclick.com"
username = "sonderdata"
password = "Fir$tP@Ss"
remote_dir = '/Demand/data/'
local_dir = '/var/src/deng-jobs/'
ignore_dir = ['/var/src/deng-jobs/jobs','/var/src/deng-jobs/python','/var/src/deng-jobs/sql','/var/src/deng-jobs/.circleci','/var/src/deng-jobs/.git']
subdir = [f.path for f in os.scandir(local_dir) if f.is_dir()]

def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

##########################################--- get files from sftp host ---####################################
#ssh_hook = SSHHook(remote_host=remote_host,
#                   username=username,
#                   password=password)
#sftp_hook = SFTPHook(ssh_hook=ssh_hook)
#for filename in sftp_hook.list_dir(remote_dir):
#    if len(filename.split('_')) == 5:
#        category = filename.split('_')[2]
#        datepart = filename.split('_')[3]
#        timepart = filename.split('_')[4].split('.')[0]
#    elif len(filename.split('_')) == 6:
#        category = filename.split('_')[2]+'_'+filename.split('_')[3]
#        datepart = filename.split('_')[4]
#        timepart = filename.split('_')[5].split('.')[0]
#    else:
#        category = 'unknown'
#        datepart = '19000000'
#        timepart = '000000'
#    sftp_hook.copy(
#        local_filepath=local_dir+category+'/'+filename,
#        remote_filepath=remote_dir+filename,
#        operation="get",
#        create_intermediate_dirs=True)
##########################################--- get files from sftp host ---####################################

ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)

sftp_hook.copy(
    local_filepath=local_dir+'group_h'+'/'+'176922_proplus_group_h_20191112_170033.csv.gz',
    remote_filepath=remote_dir+'176922_proplus_group_h_20191112_170033.csv.gz',
    operation="get",
    create_intermediate_dirs=True)

######################################-- load files to s3 --###################################
s3_hook = S3Hook()
def load_files_to_s3(dir):
    category = dir.split('/')[4]
    files = [f for f in listdir(dir) if isfile(join(dir, f))]
    for file in files:
        if fnmatch.fnmatch(file, "*.csv.gz"):
            print("loading ", category, " file from : " + local_dir + category + "/" + file + " to S3 bucket",
                  demand360_bucket, "/", category)
            s3_hook.load_file(local_dir + category + "/" + file,
                              'demand360/' + category + '/' + file,
                              bucket_name=demand360_bucket,
                              replace=True)
        else:
            print("no matching ", category, " files to load...")

#load_files_to_s3('/var/src/deng-jobs/group/')
load_files_to_s3('/var/src/deng-jobs/group_h/')
#load_files_to_s3('/var/src/deng-jobs/standard_h/')
##########################################-- load files to s3 --#########################################

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='demand360')

d360_tables = [{
    'dwh_table': 'demand360.group_h',
    'files_key': 'demand360/group_h',
    'schema': 'schemas/group_h.json'
}]


for entry in d360_tables:
    s3_file_key = demand360_bucket + '/'+ entry['files_key']
    print("Working on s3_key: " + str(s3_file_key))

    namespace, table = entry['dwh_table'].split('.')
    #latest_table = table + "_latest"
    schema_path = entry['schema']

    print("Working on namespace: ")
    print(namespace)
    print("Working on table: ")
    print(table)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(read_file(dir_path, schema_path))
    schema = table_schema.TableSchema.from_dict(schema_json)
    print(schema)
    staging_namespace = 'staging'
    staging_table = table + '_staging'
    staging_schema = schema.get_copy(tablename=staging_table,
                                     schema=staging_namespace)
    staging_schema.columns = [
        c for c in staging_schema.columns if c[0] not in ['dw_load_date','file_ref_datestr']
    ]
    print(staging_schema)
    staging_schema.metadata = {}
    #latest_table_schema.columns.append(['snapshot_date', 'date'])
    #latest_table_schema = None
    print(demand360_bucket+entry['files_key'])
    s3_key = s3_hook.list_keys(demand360_bucket,
                               prefix=entry['files_key'])
    print(s3_key)
    for s3_key in s3_hook.list_keys(demand360_bucket,
                                    prefix=entry['files_key']):
        file_ref_datestr = s3_key.split("_")[-2]
        try:
            # only work on csv.gz files
            if not s3_key.endswith(".csv.gz"):
                print(s3_key + " doesn't end with .csv.gz Skipping")
                continue
            # set up staging table
            print(s3_key)

            print("Creating and clearing staging table")
            DWH.create_table(staging_schema.to_dict(),'')
            DWH.truncate_table(staging_schema.to_dict())
            print("completed truncate table")

            # upload the files into relevant staging table w/ out the dw_load_date column
            DWH.load_csv_from_s3(staging_schema.to_dict(),
                                 s3_bucket=demand360_bucket,
                                 s3_key=s3_key,
                                 #file_format='DWH.STAGING.AIRDNA_ETL',
                                 #on_error='continue',
                                 date_format='AUTO',
                                 time_format='AUTO',
                                 compression='GZIP')
            print(s3_key)
            print("load step completed")
            print(file_ref_datestr)
            DWH.execute("""
            insert into {namespace}.{table} (
                select *
                    , cast({yyyymmdd} as varchar) as file_ref_datestr, current_date as dw_load_date
                from {staging_namespace}.{staging_table}
            );
            """.format(namespace=namespace,
                       table=table,
                       staging_namespace=staging_schema.to_dict()['schema'],
                       staging_table=staging_table,
                       yyyymmdd=file_ref_datestr))
            DWH.execute("""
            drop table {staging_namespace}.{staging_table};
            """.format(staging_namespace=staging_schema.to_dict()['schema'],
                       staging_table=staging_table))
        except Exception as e:
            print("Moving to file to failed")
            print("FIX THIS .. MOVING FAILING")
            raise e
