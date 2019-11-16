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
ignore_dir = ['/var/src/deng-jobs/jobs', '/var/src/deng-jobs/python', '/var/src/deng-jobs/sql', '/var/src/deng-jobs/.circleci', '/var/src/deng-jobs/.git']
subdir = [f.path for f in os.scandir(local_dir) if f.is_dir()]

##########################################--- get files from sftp host ---####################################
ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)
for filename in sftp_hook.list_dir(remote_dir):
    if len(filename.split('_')) == 5:
        if filename.split('_')[2] == 'group':
            category = 'file_group'
        else:
            category = filename.split('_')[2]
    elif len(filename.split('_')) == 6:
        if filename.split('_')[2] == 'group':
            category = 'file_group_h'
        else:
            category = filename.split('_')[2]+'_'+filename.split('_')[3]
    else:
        category = 'unknown'
    sftp_hook.copy(
        local_filepath=local_dir+category+'/'+filename,
        remote_filepath=remote_dir+filename,
        operation="get",
        create_intermediate_dirs=True)
##########################################--- get files from sftp host ---####################################

#ssh_hook = SSHHook(remote_host=remote_host,
#                   username=username,
#                   password=password)
#sftp_hook = SFTPHook(ssh_hook=ssh_hook)
#
#sftp_hook.copy(
#    local_filepath=local_dir+'file_group_h'+'/'+'176922_proplus_group_h_20191112_170033.csv.gz',
#    remote_filepath=remote_dir+'176922_proplus_group_h_20191112_170033.csv.gz',
#    operation="get",
#    create_intermediate_dirs=True)
#
#sftp_hook.copy(
#    local_filepath=local_dir+'file_group'+'/'+'176922_proplus_group_20190912_000000.csv.gz',
#    remote_filepath=remote_dir+'176922_proplus_group_20190912_000000.csv.gz',
#    operation="get",
#    create_intermediate_dirs=True)

######################################-- load files to s3 --###################################
s3_hook = S3Hook()
def load_files_to_s3(dir):
    category = dir.split('/')[4]
    files = [f for f in listdir(dir) if isfile(join(dir, f))]
    for file in files:
        if fnmatch.fnmatch(file, "*.csv.gz"):
            print("loading  " + category + " file from : " + local_dir + category + "/" + file + " to S3 bucket s3://" + demand360_bucket + "/" + category)
            s3_hook.load_file(local_dir + category + "/" + file,
                              'demand360/' + category + '/' + file,
                              bucket_name=demand360_bucket,
                              replace=True)
        else:
            print("no matching ", category, " files to load...")

#load_files_to_s3('/var/src/deng-jobs/capacity/')
#load_files_to_s3('/var/src/deng-jobs/compset/')
load_files_to_s3('/var/src/deng-jobs/file_group/')
load_files_to_s3('/var/src/deng-jobs/file_group_h/')
#load_files_to_s3('/var/src/deng-jobs/standard/')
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
    'dwh_table': 'demand360.file_group',
    'files_key': 'demand360/file_group',
    'schema': 'schemas/file_group.json'
},{
    'dwh_table': 'demand360.file_group_h',
    'files_key': 'demand360/file_group_h',
    'schema': 'schemas/file_group_h.json'
}, {
    'dwh_table': 'demand360.capacity',
    'files_key': 'demand360/capacity',
    'schema': 'schemas/capacity.json'
}, {
    'dwh_table': 'demand360.compset',
    'files_key': 'demand360/compset',
    'schema': 'schemas/compset.json'
}, {
    'dwh_table': 'demand360.standard_h',
    'files_key': 'demand360/standard_h',
    'schema': 'schemas/standard_h.json'
}, {
    'dwh_table': 'demand360.standard',
    'files_key': 'demand360/standard',
    'schema': 'schemas/standard.json'
}]

def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

for entry in d360_tables:
    s3_folder_ref = entry['files_key']
    s3_file_key = demand360_bucket + '/' + s3_folder_ref
    print("Working on S3 location: s3://" + s3_file_key)

    namespace, table = entry['dwh_table'].split('.')
    schema_path = entry['schema']

    print("Working on schema: ")
    print(namespace)
    print("Working on table: ")
    print(table)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(read_file(dir_path, schema_path))
    schema = table_schema.TableSchema.from_dict(schema_json)
    staging_namespace = 'staging'
    staging_table = table + '_staging'
    staging_schema = schema.get_copy(tablename=staging_table,
                                     schema=staging_namespace)

    staging_schema.columns = [c for c in staging_schema.columns if c[0] not in ['file_ref_datetime_str', 'dw_load_date']]
    staging_schema_columns = [colname[0] for colname in staging_schema.columns]
    staging_schema_columns_str = ",".join(staging_schema_columns)

    staging_schema.metadata = {}

    s3_key = s3_hook.list_keys(demand360_bucket,
                               prefix=s3_folder_ref)
    for s3_key in s3_hook.list_keys(demand360_bucket,
                                    prefix=s3_folder_ref):
        print("Working on S3 file: s3://" + demand360_bucket + "/" + s3_key)
        file_ref_datetime_str = s3_key.split("_")[-2]+"_"+s3_key.split("_")[-1].split(".")[0]
        try:
            # only work on csv.gz files
            if not s3_key.endswith(".csv.gz"):
                print(demand360_bucket + "/" + s3_key + " doesn't end with .csv.gz Skipping")
                continue

            print("compare S3 file path (extract) literal : " + s3_key.split("/")[1] + " to match schema-table : " + s3_folder_ref.split("/")[1])
            # for group_h or standard_h in group or standard file key matches(respectively)
            if s3_key.split("/")[1] != s3_folder_ref.split("/")[1]:
                print("S3 file path literal : " + s3_key.split("/")[1] + " didn't match schema-table : " + s3_folder_ref.split("/")[1] + "... skipping S3 file path; moving to next S3 file path location...")
                continue

            print("S3 folder : " + s3_key.split("/")[1] + " matches with schema-table : " + s3_folder_ref.split("/")[1])
            print("proceeding to table load steps...")
            # set up staging table
            print("creating staging table as... " + staging_schema.to_dict()['schema'] + "." + staging_table )
            DWH.create_table(staging_schema.to_dict(), '')
            DWH.truncate_table(staging_schema.to_dict())
            print("staging table truncated...")

            # upload the files into relevant staging table w/ out the file_ref_datetime_str & dw_load_date column
            # i.e. source file columns AS-IS
            DWH.load_csv_from_s3(staging_schema.to_dict(),
                                 s3_bucket=demand360_bucket,
                                 s3_key=s3_key,
                                 date_format='AUTO',
                                 time_format='AUTO',
                                 compression='GZIP')
            print("sftp source file identifier : date-timestamp = ", file_ref_datetime_str)
            print("loading S3 file to Snowflake table, status ...")
            print("s3://" + demand360_bucket + "/" + s3_key + " file load to staging table  " + staging_schema.to_dict()['schema'] + "." + staging_table + "  -- DONE")

            # insert records from file only if not present, file is identified from the date-timestamp
            DWH.execute("""
                insert into {namespace}.{table} (
                select 
                {staging_schema_columns_str},
                file_ref_datetime_str,
                current_date as dw_load_date
                from
                (
                select 
                {staging_schema_columns_str},
                cast('{yyyymmdd_HHMMSS}' as varchar) as file_ref_datetime_str
                from {staging_namespace}.{staging_table}
                  
                minus
                  
                select
                {staging_schema_columns_str},
                file_ref_datetime_str
                from {namespace}.{table}
                )
                );
            """.format(namespace=namespace,
                       table=table,
                       staging_namespace=staging_schema.to_dict()['schema'],
                       staging_table=staging_table,
                       yyyymmdd_HHMMSS=file_ref_datetime_str,
                       staging_schema_columns_str=staging_schema_columns_str))
            print("inserted net-new records to: ", namespace + "." + table)
            DWH.execute("""
            drop table {staging_namespace}.{staging_table};
            """.format(staging_namespace=staging_schema.to_dict()['schema'],
                       staging_table=staging_table))
            print("dropped staging table: ", staging_schema.to_dict()['schema'] + "." + staging_table)
            print("doing it again for rest of files matching S3 file path : s3://" + demand360_bucket + "/" + s3_folder_ref)
        except Exception as e:
            print("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
            raise e

print("All Done :-) Good day !!!")
