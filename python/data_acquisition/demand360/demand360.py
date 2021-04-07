import csv
import json
import os
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.sftp_hook import SFTPHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.ssh_hook import SSHHook

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

snowflake_default_config = get_snowflake_default_config()

DATADOG_METRIC = "airflow.jobs.demand360"

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account=snowflake_default_config.account,
    role=snowflake_default_config.role,
    schema=snowflake_default_config.schema,
    database=snowflake_default_config.database,
)

demand360_s3_bucket = os.getenv("S3_BUCKET", None)
assert demand360_s3_bucket is not None, "S3 bucket cannot be none"


try:
    sftp_username = os.environ["D360_SFTP_USER_UPLOAD"]
    sftp_password = os.environ["D360_SFTP_PASSWORD_UPLOAD"]
except KeyError:
    raise ValueError(
        "Both the 'D360_SFTP_USER_UPLOAD' and 'D360_SFTP_PASSWORD_UPLOAD' environment variables "
        "must be set with the credentials to access the Demand360 SFTP server."
    )


s3_hook = S3Hook()
ssh_hook = SSHHook(
    remote_host="sftp.travelclick.com", username=sftp_username, password=sftp_password
)
sftp_hook = SFTPHook(ssh_hook)


def save_sql_result_to_csv(abs_path, config):

    name = config["name"]
    sql_path = f"sql/{name}_feed.sql"

    sql_abs_path = get_relative_file_path(sql_path, __file__)

    with (open(sql_abs_path, "r")) as f:
        sql_str = f.read()
    print(sql_str)

    df = DWH.query_to_df(sql_str, column_name_tolower=True)

    QUOTING_MODES = {"none": csv.QUOTE_NONE, "minimal": csv.QUOTE_MINIMAL}
    quoting_mode = config["detail"]["output_format"]["quoting"].lower()

    try:
        quoting = QUOTING_MODES[quoting_mode]
    except KeyError:
        raise ValueError(
            f"Unrecognized quoting mode: '{quoting_mode}'. "
            f"Acceptable values are {sorted(QUOTING_MODES.keys())}"
        )

    df.to_csv(
        path_or_buf=config["detail"]["local_feed_file_template"],
        sep=config["detail"]["output_format"]["sep"],
        index=config["detail"]["output_format"]["index"],
        quoting=quoting,
        encoding=config["detail"]["output_format"]["encoding"],
    )


def write_to_s3(config, execution_date):
    execution_date_nodash = execution_date.strftime("%Y%m%d")
    execution_datetime = execution_date.strftime("%Y%m%d%H%M")

    s3_location = config["detail"]["s3_prefix_template"].format(
        execution_date_nodash, execution_datetime
    )

    # selectiong only columns in the whitelist
    s3_hook.load_file(
        config["detail"]["local_feed_file_template"],
        s3_location,
        bucket_name=demand360_s3_bucket,
        replace=True,
    )
    print("Finished write to {}".format(s3_location))


def upload_file_to_demand360(config, execution_date):

    sftp_hook.copy(
        remote_host="sftp.travelclick.com",
        local_filepath=config["detail"]["local_feed_file_template"],
        remote_filepath=config["detail"]["remote_filepath"].format(
            execution_date.strftime("%Y%m%d"), execution_date.strftime("%Y%m%d%H%M")
        ),
    )


def main():

    execution_date = datetime.now()

    abs_path = os.path.dirname(os.path.abspath(__file__))

    job_json_path = get_relative_file_path("job_detail.json", __file__)
    with open(job_json_path, "r") as f:
        configuration = json.load(f)

    for config in configuration["config"]:
        save_sql_result_to_csv(abs_path, config)
        write_to_s3(config, execution_date)
        upload_file_to_demand360(config, execution_date)


if __name__ == "__main__":
    main()
