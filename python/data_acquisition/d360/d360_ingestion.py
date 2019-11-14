from ssh_hook import SSHHook
from sftp_hook import SFTPHook
#from util import datetime
#import fnmatch
#from s3_hook import S3Hook

#s3_hook = S3Hook()
#demand360_bucket = 'sonder-datalake-dev'
#root_bucket = 'demand360/group_h'
#file_list = s3_hook.list_keys(bucket_name=demand360_bucket,prefix=root_bucket)
#print(file_list)

#now = datetime.now()
#datestamp = now.strftime("%Y%m%d")
#timestamp = now.strftime("%H%M%S")

remote_host = "sftp.travelclick.com"
username = "sonderdata"
password = "Fir$tP@Ss"
remote_dir = '/Demand/data/'
local_dir = '/var/src/deng-jobs/'
#LOCAL_FILE_NAME = localdir+'{}_file_{{datestamp}}_{{timestamp}}.csv.gz'

ssh_hook = SSHHook(remote_host = remote_host,
                   username = username,
                   password = password)

sftp_hook = SFTPHook(ssh_hook=ssh_hook)

def derive_categories_from_filenames(filename):
    if len(filename.split('_')) == 5:
        category = filename.split('_')[2]
        datepart = filename.split('_')[3]
        timepart = filename.split('_')[4].split('.')[0]
    elif len(filename.split('_')) == 6:
        category = filename.split('_')[2]+'_'+filename.split('_')[3]
        datepart = filename.split('_')[4]
        timepart = filename.split('_')[5].split('.')[0]
    else:
        category = 'unknown'
        datepart = '19000000'
        timepart = '000000'
#    print(filename, category, datepart, timepart)
    return(filename, category, datepart, timepart)
#   if fnmatch.fnmatch(filename, "176922_proplus_capacity_{datestamp}_{timestamp}.csv.gz"):
#        print(filename,'capacity',datestamp,timestamp)
for filename in sftp_hook.list_dir(remote_dir):
    if len(filename.split('_')) == 5:
        category = filename.split('_')[2]
        datepart = filename.split('_')[3]
        timepart = filename.split('_')[4].split('.')[0]
    elif len(filename.split('_')) == 6:
        category = filename.split('_')[2]+'_'+filename.split('_')[3]
        datepart = filename.split('_')[4]
        timepart = filename.split('_')[5].split('.')[0]
    else:
        category = 'unknown'
        datepart = '19000000'
        timepart = '000000'
    sftp_hook.copy(
        local_filepath=local_dir+category+'/'+filename,
        remote_filepath=remote_dir+filename,
        operation="get",
        create_intermediate_dirs=True)

 #   derive_categories_from_filenames(filename)

#sftp_hook.copy(
#    remote_host=remote_host,
#    local_filepath=local_dir+'176922_proplus_group_h_20191112_170033.csv.gz',
#    remote_filepath=remote_dir+'176922_proplus_group_h_20191112_170033.csv.gz',
#    operation='get')

##################################################
#get_capacity_files_from_demand360 = sftp_hook.copy(
#    remote_host=remote_host,
#    local_filepath=LOCAL_FILE_NAME.format('capacity'),
#    remote_filepath=remote_dir+'176922_proplus_capacity_{{datestamp}}_{{timestamp}}.csv.gz',
#    operation="get")
##################################################