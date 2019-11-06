from ssh_hook import SSHHook
from sftp_hook import SFTPHook

remote_host = "sftp.travelclick.com"
username = "sonderdata"
password = "Fir$tP@Ss"
remote_dir = '/Demand/data/'
local_dir = '/var/tmp/d360'

ssh_hook = SSHHook(remote_host=remote_host,
                   username=username,
                   password=password)

sftp_hook = SFTPHook(ssh_hook=ssh_hook)

sftp_hook.copy(
    remote_host=remote_host,
    local_filepath='group_20190912_000000.csv.gz',
    remote_filepath='/Demand/data/176922_proplus_group_20190912_000000.csv.gz',
    operation='get')
