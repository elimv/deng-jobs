import fnmatch
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.sftp_hook import SFTPHook
from dengbase.ssh_hook import SSHHook
from dengbase.util import Util, os, sys

from python.utils.get_file_path import get_relative_file_path

LOG = Util.get_logger(__name__)
demand360_bucket = str(os.getenv("S3_BUCKET"))
demand360_folder = "demand360"
archived_folder = "archived_demand360"
remote_host = "sftp.travelclick.com"
username = os.getenv("D360_SFTP_USER")
password = os.getenv("D360_SFTP_PASSWORD")
remote_archive_dir = "/Demand/data/archived/"
file_download_path = "python/data_acquisition/demand360/"
aws_creds = AwsHook().get_credentials(region_name="us-east-1")
s3_hook = S3Hook()
ssh_hook = SSHHook(remote_host=remote_host, username=username, password=password)
sftp_hook = SFTPHook(ssh_hook=ssh_hook)


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


LOG.info("archiving processed files to sftp host: " + remote_host + remote_archive_dir)
for s3_key in s3_hook.list_keys(demand360_bucket, prefix=archived_folder):
    file_name = s3_key.split("/")[-1]
    LOG.info("processing for archival... " + file_name)
    s3_hook.download_file(bucket_name=demand360_bucket, key=s3_key, download_file=file_name)
    LOG.info("downloaded... ")
    if fnmatch.fnmatch(file_name, "*.csv.gz"):
        sftp_hook.copy(
            local_filepath=file_name,
            remote_filepath=remote_archive_dir + file_name,
            operation="put",
            create_intermediate_dirs=True,
        )
    LOG.info("completed archival... " + file_name)
    LOG.info(s3_key)
    LOG.info("next file... ")
LOG.info("completed - archiving processed files to sftp host: " + remote_host + remote_archive_dir)
LOG.info("D360 - Files ingestion to Snowflake, All Done :-) Good day !!!")
