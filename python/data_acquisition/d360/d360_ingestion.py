from ssh_hook import SSHHook
from sftp_hook import SFTPHook


remote_host = "sftp.travelclick.com"
username = "sonderdata"
password = "Fir$tP@Ss"
remote_dir = '/Demand/data/'
local_dir = '/var/tmp/d360'

get_group_file_from_demand360 = SFTPOperator(
    ssh_conn_id = 'ssh_default',
    remote_host = remote_host,
    username = username,
    password = password,
    local_filepath = '/var/tmp/d360/group/group_20190912_000000.csv.gz',
    remote_filepath = '/Demand/data/176922_proplus_group_20190912_000000.csv.gz',
    operation = 'get',
    task_id = 'get_group_file_from_demand360')
