import json
import fnmatch
import table_schema
from ssh_hook import SSHHook
from sftp_hook import SFTPHook
from util import os
from os import listdir
from os.path import isfile, join
from s3_hook import S3Hook

demand360_bucket = 'sonder-datalake-prod'
remote_host = "sftp.travelclick.com"
username = os.getenv("D360_SFTP_USER")
password = os.getenv("D360_SFTP_PASSWORD")
remote_dir = '/Demand/data/'
local_dir = '/var/src/deng-jobs/'

s3_hook = S3Hook()

#to-do: 1. publish to datadag
#to-do: 2. credentials in secrets manager

def derive_filename_category(file):
    if len(file.split('_')) == 5:
        if file.split('_')[2] == 'group':
            category = 'file_group'
        else:
            category = file.split('_')[2]
    elif len(file.split('_')) == 6:
        if file.split('_')[2] == 'group':
            category = 'file_group_h'
        else:
            category = file.split('_')[2]+'_'+file.split('_')[3]
    else:
        category = 'unknown'
    return category

def load_files_to_s3(dir):
    category = dir.split('/')[4]
    files = [f for f in listdir(dir) if isfile(join(dir, f))]
    for file in files:
        if fnmatch.fnmatch(file, "*.csv.gz"):
            print("loading  " + "group_h" + " file from : " + local_dir + category + "/" + file + " to S3 bucket s3://" + demand360_bucket + "/" + category)
            s3_hook.load_file(local_dir + category + "/" + file,
                              'demand360/' + category + '/' + file,
                              bucket_name=demand360_bucket,
                              replace=True)
        else:
            print("no matching ", category, " files to load...")

##########################################--- get files from sftp host ---####################################
ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)
for filename in sftp_hook.list_dir(remote_dir):
    if derive_filename_category(filename) == 'file_group_h':
        sftp_hook.copy(
            local_filepath=local_dir+derive_filename_category(filename)+'/'+filename,
            remote_filepath=remote_dir+filename,
            operation="get",
            create_intermediate_dirs=True)
    else:
        continue
##########################################--- get files from sftp host ---#####################################
###############################################-- load files to s3 --###########################################
load_files_to_s3('/var/src/deng-jobs/file_group_h/')
###############################################-- load files to s3 --###########################################

print("sftp copy to S3 done for " + "group_h" + " files, proceed to next step...")
