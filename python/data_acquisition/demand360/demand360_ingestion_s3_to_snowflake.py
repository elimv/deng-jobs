import json
import fnmatch
from dengbase import table_schema
from dengbase.ssh_hook import SSHHook
from dengbase.sftp_hook import SFTPHook
from dengbase.util import os
from os import listdir
from os.path import isfile, join
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.aws.aws_hook import AwsHook

demand360_bucket = 'sonder-datalake-prod'
remote_host = "sftp.travelclick.com"
username = os.getenv("D360_SFTP_USER")
password = os.getenv("D360_SFTP_PASSWORD")
remote_archive_dir = '/Demand/data/archived/'
local_dir = '/var/src/deng-jobs/'
file_download_path = 'python/data_acquisition/demand360/'

aws_creds = AwsHook().get_credentials(region_name='us-east-1')

s3_hook = S3Hook()
ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)


##################################################-- S3 to Snowflake: csv.gzip --################################################

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='demand360')

d360_tables = [
    {
        'dwh_table': 'demand360.capacity',
        'files_key': 'demand360/capacity',
        'schema': 'schemas/capacity.json'
    },
    {
        'dwh_table': 'demand360.compset',
        'files_key': 'demand360/compset',
        'schema': 'schemas/compset.json'
    },
    {
        'dwh_table': 'demand360.file_group',
        'files_key': 'demand360/file_group',
        'schema': 'schemas/file_group.json'
    },
    {
        'dwh_table': 'demand360.file_group_h',
        'files_key': 'demand360/file_group_h',
        'schema': 'schemas/file_group_h.json'
    },
    {
        'dwh_table': 'demand360.standard',
        'files_key': 'demand360/standard',
        'schema': 'schemas/standard.json'
    },
    {
        'dwh_table': 'demand360.standard_h',
        'files_key': 'demand360/standard_h',
        'schema': 'schemas/standard_h.json'
    }
]


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def generate_archive_path(source_key):
    actual_file_name = source_key.split('/')[-1]
    # s3_folder_ref = source_key.split('/')[-3] + "/" + source_key.split('/')[-2]
    archive_folder_ref = 'archived_demand360' + "/" + source_key.split('/')[-2]
    archived_file_key = archive_folder_ref + "/" + actual_file_name
    if source_key is None or archived_file_key is None:
        print("s3 file not available... something bad happened, DEBUG/FIX !!")
    return [source_key, archived_file_key]


def move_file_to_archive_s3(source_bucket_key,
                            destination_bucket_keys,
                            source_bucket_name=None,
                            destination_bucket_name=None,
                            source_version_id=None):
    if not isinstance(destination_bucket_keys, list):
        destination_bucket_keys = [destination_bucket_keys]
    for destination_bucket_key in destination_bucket_keys:
        print("Working on source_key: s3://{}/{} and destination_key: s3://{}/{}".format(
            source_bucket_name, source_bucket_key, destination_bucket_name,
            destination_bucket_key))
        response = s3_hook.copy_object(source_bucket_key,
                                       destination_bucket_key,
                                       source_bucket_name,
                                       destination_bucket_name)

        if response['ResponseMetadata']['HTTPStatusCode'] != 200:
            raise e
        else:
            print("Copied s3://{}/{} to s3://{}/{}".format(source_bucket_name,
                                                           source_bucket_key,
                                                           destination_bucket_name,
                                                           destination_bucket_key))

    response = s3_hook.delete_objects(source_bucket_name,
                                      source_bucket_key)
    print("Deleted {}/{}".format(source_bucket_name, source_bucket_key))
    return response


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

    staging_schema.columns = [c for c in staging_schema.columns if
                              c[0] not in ['file_ref_datetime_str', 'dw_load_date']]
    staging_schema_columns = [colname[0] for colname in staging_schema.columns]
    staging_schema_columns_str = ",".join(staging_schema_columns)

    staging_schema.metadata = {}

    archived_s3_key = s3_hook.list_keys(demand360_bucket,
                                        prefix='archived_' + s3_folder_ref)
    extract_key = [s.replace('archived_', '') for s in archived_s3_key]

    for s3_key in s3_hook.list_keys(demand360_bucket,
                                    prefix=s3_folder_ref):
        print("Working on S3 file: s3://" + demand360_bucket + "/" + s3_key)
        file_ref_datetime_str = s3_key.split("_")[-2] + "_" + s3_key.split("_")[-1].split(".")[0]
        try:
            # if key present in archive folder then skip
            if s3_key in extract_key:
                print("Filename " + s3_key.split('/')[
                    -1] + " exists in archived location s3://" + demand360_bucket + "/" + generate_archive_path(s3_key)[
                          1] + " ...skipping steps for Snowflake load, moving to next file")
                continue

            # only work on csv.gz files
            if not s3_key.endswith(".csv.gz"):
                print(demand360_bucket + "/" + s3_key + " doesn't end with .csv.gz Skipping")
                continue

            print("compare S3 file path (extract) literal : " + s3_key.split("/")[1] + " to match schema-table : " +
                  s3_folder_ref.split("/")[1])

            # skip '_h' matches group_h or standard_h in group or standard file key matches(respectively)
            if s3_key.split("/")[1] != s3_folder_ref.split("/")[1]:
                print("S3 file path literal : " + s3_key.split("/")[1] + " didn't match schema-table : " +
                      s3_folder_ref.split("/")[
                          1] + "... skipping S3 file path; moving to next S3 file path location...")
                continue

            print("S3 folder : " + s3_key.split("/")[1] + " matches with schema-table : " + s3_folder_ref.split("/")[1])
            print("proceeding to table load steps...")
            # set up staging table
            print("creating staging table as... " + staging_schema.to_dict()['schema'] + "." + staging_table)
            DWH.create_table(staging_schema.to_dict(), '')
            DWH.truncate_table(staging_schema.to_dict())
            print("staging table truncated...")

            # upload the files into relevant staging table w/ out the file_ref_datetime_str & dw_load_date column
            # i.e. source file columns AS-IS
            DWH.load_csv_from_s3(staging_schema.to_dict(),
                                 s3_bucket=demand360_bucket,
                                 s3_key=s3_key,
                                 aws_key_id=aws_creds[0],
                                 aws_secret_key=aws_creds[1],
                                 aws_session_token=aws_creds[2],
                                 date_format='AUTO',
                                 time_format='AUTO',
                                 compression='GZIP')
            print("sftp source file identifier : date-timestamp = ", file_ref_datetime_str)
            print("loading S3 file to Snowflake table, status ...")
            print(
                "s3://" + demand360_bucket + "/" + s3_key + " file load to staging table  " + staging_schema.to_dict()[
                    'schema'] + "." + staging_table + "  -- DONE")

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
            print("inserted net-new records to: " + namespace + "." + table)
            DWH.execute("""
            drop table {staging_namespace}.{staging_table};
            """.format(staging_namespace=staging_schema.to_dict()['schema'],
                       staging_table=staging_table))
            print("dropped staging table: ", staging_schema.to_dict()['schema'] + "." + staging_table)

            print("generating archive path for the files worked on as... ", generate_archive_path(s3_key))
            print("archiving processed files - moving from s3://" + demand360_bucket + "/" +
                  generate_archive_path(s3_key)[0] + " to archive path s3://" + demand360_bucket + "/" +
                  generate_archive_path(s3_key)[1])

            move_file_to_archive_s3(generate_archive_path(s3_key)[0],
                                    generate_archive_path(s3_key)[1],
                                    source_bucket_name=demand360_bucket,
                                    destination_bucket_name=demand360_bucket)

            print("archiving processed file " + generate_archive_path(s3_key)[1].split("/")[-1] + " to local " + local_dir + file_download_path)
            s3_hook.download_file(bucket_name=demand360_bucket,
                                  key=generate_archive_path(s3_key)[1],
                                  download_file=generate_archive_path(s3_key)[1].split("/")[-1])
            print("doing it again for rest of files matching S3 file path : s3://" + demand360_bucket + "/" + s3_folder_ref)
        except Exception as e:
            print("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
            raise e
    print("completed load of " + s3_folder_ref.split("/")[1] + " files to Snowflake table : " + namespace + "." + table)

#################################################-- S3 to Snowflake: csv.gzip --############################################################

#################################################-- archiving to sftp from local --############################################################
print("archiving processed files to sftp host: " + remote_host + remote_archive_dir)
local_dir_file_list = listdir(local_dir+file_download_path)
for file_name in local_dir_file_list:
    if fnmatch.fnmatch(file_name, "*.csv.gz"):
        sftp_hook.copy(
            local_filepath=local_dir+file_download_path+file_name,
            remote_filepath=remote_archive_dir+file_name,
            operation="put",
            create_intermediate_dirs=True)
print("completed - archiving processed files to sftp host: " + remote_host + remote_archive_dir)
#################################################-- archiving to sftp from local --############################################################


print("D360 - Files ingestion to Snowflake, All Done :-) Good day !!!")
