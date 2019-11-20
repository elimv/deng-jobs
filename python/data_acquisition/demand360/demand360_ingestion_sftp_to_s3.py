import json
import fnmatch
import table_schema
from ssh_hook import SSHHook
from sftp_hook import SFTPHook
from util import os
from os import listdir
from os.path import isfile, join, exists
from s3_hook import S3Hook

demand360_bucket = 'sonder-datalake-prod'
remote_host = "sftp.travelclick.com"
username = os.getenv("D360_SFTP_USER")
password = os.getenv("D360_SFTP_PASSWORD")
remote_dir = '/Demand/data/'
local_dir = '/var/src/deng-jobs/'
archive_dir = '/Demand/data/archived/'

s3_hook = S3Hook()

def derive_filename_category(file_name):
    if len(file_name.split('_')) == 5:
        if file_name.split('_')[2] == 'group':
            category = 'file_group'
        else:
            category = file_name.split('_')[2]
    elif len(file_name.split('_')) == 6:
        if file_name.split('_')[2] == 'group':
            category = 'file_group_h'
        else:
            category = file_name.split('_')[2]+'_'+file_name.split('_')[3]
    else:
        category = ''
    return category

def load_files_to_s3(dir):
    category = dir.split('/')[4]
    if exists(dir) == True:
        files = [f for f in listdir(dir) if isfile(join(dir, f))]
        unique_files = list(set(files))
        for file_name in unique_files:
            if fnmatch.fnmatch(file_name, "*.csv.gz"):
                print("loading " + category + " file from : " + local_dir + category + "/" + file_name + " to S3 bucket as s3://" + demand360_bucket + "/demand360/" + category + "/" + file_name)
                s3_hook.load_file(local_dir + category + "/" + file_name,
                                  'demand360/' + category + '/' + file_name,
                                  bucket_name=demand360_bucket,
                                  replace=True)
            else:
                print("no matching ", category, " files to load...")
        print("completed loading of all  " + category + " files " + "to S3 bucket-file path s3://" + demand360_bucket + "/demand360/" + category)
    else:
        print("No new files to process...")


##########################################--- get files from sftp host ---####################################
ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)

archive_file_list = sftp_hook.list_dir(archive_dir)
remote_dir_file_list = sftp_hook.list_dir(remote_dir)
for file_name in remote_dir_file_list:
    if file_name not in archive_file_list and fnmatch.fnmatch(file_name, "*.csv.gz"):
        sftp_hook.copy(
            local_filepath=local_dir+derive_filename_category(file_name)+'/'+file_name,
            remote_filepath=remote_dir+file_name,
            operation="get",
            create_intermediate_dirs=True)
print("completed file transfer from sftp host: " + remote_host + " remote directory " + remote_dir + " to local path " + local_dir)

##########################################--- get files from sftp host ---#####################################

########################################-- load files to s3 & archive in sftp host --####################################
file_category = [
{
    'category': 'capacity',
    'local_dir': '/var/src/deng-jobs/capacity/'
},
{
    'category': 'compset',
    'local_dir': '/var/src/deng-jobs/compset/'
},
{
    'category': 'file_group',
    'local_dir': '/var/src/deng-jobs/file_group/'
},
{
    'category': 'file_group_h',
    'local_dir': '/var/src/deng-jobs/file_group_h/'
},
{
    'category': 'standard',
    'local_dir': '/var/src/deng-jobs/standard/'
},
{
    'category': 'standard_h',
    'local_dir': '/var/src/deng-jobs/standard_h/'
}
]

for entry in file_category:
    category = entry['category']
    loc_dir = entry['local_dir']
    load_files_to_s3(loc_dir)
    #print(category + " file load to S3 completed, proceed for archiving processed files on sftp host...")
    #if exists(loc_dir) == True:
    #    for file_name in listdir(loc_dir):
    #        sftp_hook.copy(
    #            local_filepath=loc_dir+file_name,
    #            remote_filepath=remote_dir+'archived/'+file_name,
    #            operation="put",
    #            create_intermediate_dirs=True)
    #    print(category + " files archiving completed; archive location sftp host: " + remote_host + " location : " + archive_dir )


########################################-- load files to s3 & archive in sftp host --####################################

print("All Files in sftp host " + remote_host + " copied to S3 s3://" + demand360_bucket + "/demand360/ Transferred files archived to " + archive_dir + " ; proceeding to next step...")
