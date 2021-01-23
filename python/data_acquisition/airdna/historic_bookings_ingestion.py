import copy
import json
from collections import defaultdict
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util, os, sys
from jinja2 import Template

from python.snowflake_default_config import snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

## get from deng-base
LOG = Util.get_logger(__name__)
# LOG.setLevel(logging.DEBUG)

aws_creds = AwsHook().get_credentials(region_name="us-east-1")
# print out to double check in staging
LOG.info(f"Aws key {aws_creds[0]}, secrete key {aws_creds[1]}, token {aws_creds[2]}")

try:
    dest_database = os.environ["DEST_DATABASE"]
except KeyError as exc:
    raise ValueError(
        "The environment variable `DEST_DATABASE` must be set to the name of the database to use!"
    ) from exc

try:
    s3_bucket = os.getenv("S3BUCKET", "sonder-datalake-prod")
except KeyError as exc:
    raise ValueError(
        "The environment variable `S3BUCKET` must be set to the name of the S3 bucket to use!"
    ) from exc

s3_connection = S3Hook()
SNOWFLAKE = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    database=dest_database,
    account=snowflake_default_config.account,
    role=snowflake_default_config.role,
    schema=snowflake_default_config.schema,
)


EXECUTION_TASKS = [{"schema": "schemas/historic_bookings.json"}]


def dedup(snowflake_connection, staging_schema, schema_json, final_table_clone):

    # Now further reduce potential duplicates
    sql_create_dedup = (
        "create or replace table {database}.{schema}.historic_bookings_dedup "
        "like {database}.{staging_schema}.{tablename} copy grants".format(
            database=final_table_clone["database"],
            schema=schema_json["schema"],
            staging_schema=final_table_clone["schema"],
            tablename=final_table_clone["tablename"],
        )
    )

    LOG.info("create dedup table: \n===>%s", sql_create_dedup)
    snowflake_connection.execute(sql_create_dedup)

    sql_insert = """insert into {database}.{schema}.historic_bookings_dedup
                 (select property_id, target_date, status, booked_date, price_usd, price_native,
                        currency_native, reservation_id, report_date
                 from
                    (select *, row_number() over(partition by property_id, target_date order by report_date desc)
                    as rn from {database}.{staging_schema}.{tablename}) where rn = 1)""".format(
        database=final_table_clone["database"],
        schema=schema_json["schema"],
        tablename=final_table_clone["tablename"],
        staging_schema=staging_schema["schema"],
    )

    LOG.info("insert into dedup table: \n=>%s", sql_insert)
    snowflake_connection.execute(sql_insert)

    # swap the deduped table with the prod table
    sql_alter = (
        "alter table {database}.{schema}.{tablename} "
        "swap with {database}.{schema}.historic_bookings_dedup".format(
            database=final_table_clone["database"],
            schema=schema_json["schema"],
            tablename=schema_json["tablename"],
        )
    )

    LOG.info("alter with the dedup table: \n=>%s", sql_alter)
    snowflake_connection.execute(sql_alter)

    # drop the deduped table
    sql_drop = "drop table {database}.{schema}.historic_bookings_dedup".format(
        database=final_table_clone["database"], schema=schema_json["schema"]
    )

    LOG.info("drop deduped table:\n=> %s", sql_drop)
    snowflake_connection.execute(sql_drop)


def ingest_data(file_list, snowflake_connection, staging_schema, schema_json, final_table_clone):

    for report_date, s3_keys in file_list.items():

        sql_drop_table = "drop table if exists {database}.{schema}.{table}".format(
            database=staging_schema["database"],
            schema=staging_schema["schema"],
            table=staging_schema["tablename"],
        )

        LOG.info("Always start with a clean staging table \n===>%s", sql_drop_table)
        snowflake_connection.execute(sql_drop_table)
        snowflake_connection.create_table(staging_schema, "")

        # loop through all the files and ingest into the staging table.
        # first truncate the staging table
        LOG.info("Report date %s", report_date)
        for key in s3_keys:
            try:
                # upload the files into relevant staging table w/ out the report_date column

                file_format = """
                                   TYPE = CSV
                                   RECORD_DELIMITER = '\\n'
                                   FIELD_DELIMITER = ','
                                   FILE_EXTENSION = None
                                   SKIP_HEADER = 1
                                   TIMESTAMP_FORMAT = AUTO
                                   BINARY_FORMAT = HEX
                                   ESCAPE = NONE
                                   ESCAPE_UNENCLOSED_FIELD = NONE
                                   TRIM_SPACE = FALSE
                                   FIELD_OPTIONALLY_ENCLOSED_BY = '\"'
                                   NULL_IF =  ''
                                   ERROR_ON_COLUMN_COUNT_MISMATCH = FALSE
                                   VALIDATE_UTF8 = TRUE
                                   EMPTY_FIELD_AS_NULL = TRUE
                                   SKIP_BYTE_ORDER_MARK = TRUE
                                   ENCODING = 'UTF8' """

                snowflake_connection.load_csv_from_s3(
                    staging_schema,
                    s3_bucket=schema_json["bucket"],
                    s3_key=key,
                    aws_key_id=aws_creds[0],
                    aws_secret_key=aws_creds[1],
                    aws_session_token=aws_creds[2],
                    file_format=file_format,
                    compression="AUTO",
                    date_format="'YYYY-MM-DD'",
                    time_format="AUTO",
                    addl_file_format="",
                )
                LOG.info("loaded file %s", key)

            except Exception as e:
                # copy the file to the failed directory
                pass

        try:
            sql = (
                "alter table {database}.{schemaname}.{tablename} "
                "add column report_date varchar(64) default '{report_date}' ".format(
                    database=staging_schema["database"],
                    schemaname=staging_schema["schema"],
                    tablename=staging_schema["tablename"],
                    report_date=report_date,
                )
            )

            # add report_date column to the staging table.
            LOG.info("Append report date to staging table \n===> %s", sql)
            snowflake_connection.execute(sql)

            # insert data
            sql_insert = """
                 insert into {database}.{schema}.{table}
                     select * from {database}.{staging_schema}.{staging_table}
                 ;
                 """.format(
                database=final_table_clone["database"],
                schema=final_table_clone["schema"],
                table=final_table_clone["tablename"],
                staging_schema=staging_schema["schema"],
                staging_table=staging_schema["tablename"],
            )

            snowflake_connection.execute(sql_insert)

            LOG.info("Insert data into final table clone: \n===>%s", sql_insert)

        except Exception as e:
            # drop the intermediate (final_table_clone) table and raise and error to
            # abort ingestion
            sql_drop_table = "drop table if exists {database}.{schema}.{table}".format(
                database=final_table_clone["database"],
                schema=final_table_clone["schema"],
                table=final_table_clone["tablename"],
            )

            snowflake_connection.execute(sql_drop_table)

            raise e


def main():

    # for each execution task
    for task in EXECUTION_TASKS:

        table_schema_path = task["schema"]
        schema_file_path = get_relative_file_path(table_schema_path, __file__)

        with open(schema_file_path) as f:
            tm = Template(f.read())
            schema_str = tm.render(dest_database=dest_database, s3_bucket=s3_bucket)
            schema_json = json.loads(schema_str)

        file_list = defaultdict(list)

        # get a list of files in S3
        for s3_key in s3_connection.list_keys(
            schema_json["bucket"], prefix=schema_json["key_prefix"]
        ):
            if not s3_key.endswith(".csv"):
                LOG.info("%s doesn't end with .csv. Skipping", s3_key)
                continue

            report_date = s3_key.split("_")[-1].split(".")[0]

            file_list[report_date].append(s3_key)

        if not file_list:
            LOG.info("No files to ingest")
            return

        # schema used to store raw data
        staging_schema = {}
        staging_schema["database"] = schema_json["database"]
        staging_schema["schema"] = schema_json["staging_schema"]
        staging_schema["tablename"] = schema_json["staging_table_name"]
        staging_schema["columns"] = schema_json["raw_columns"]

        # temp schema used to store a clone of final table
        final_table_clone = copy.deepcopy(staging_schema)
        final_table_clone["tablename"] = schema_json["tablename"] + "_clone"

        LOG.info("Staging= %s", Util.pretty(json.dumps(staging_schema)))
        LOG.info("Cloned = %s", Util.pretty(json.dumps(final_table_clone)))

        # clone the prod table into the staging schema
        sql_drop = "drop table if exists {database}.{schema}.{tablename}".format(
            database=final_table_clone["database"],
            schema=final_table_clone["schema"],
            tablename=final_table_clone["tablename"],
        )

        LOG.info("Prepare to clone prod table to staging schema \n===> %s", sql_drop)
        SNOWFLAKE.execute(sql_drop)

        sql_clone = (
            "create table {database}.{final_schema}.{final_tablename} "
            "clone {database}.{schema}.{tablename} copy grants ".format(
                database=schema_json["database"],
                final_schema=final_table_clone["schema"],
                final_tablename=final_table_clone["tablename"],
                schema=schema_json["schema"],
                tablename=schema_json["tablename"],
            )
        )

        LOG.info("Clone prod table to staging schema \n===> %s", sql_clone)
        SNOWFLAKE.execute(sql_clone)

        ingest_data(file_list, SNOWFLAKE, staging_schema, schema_json, final_table_clone)

        dedup(SNOWFLAKE, staging_schema, schema_json, final_table_clone)

        # move files to done.
        for report_date, s3_keys in file_list.items():
            for key in s3_keys:
                s3_connection.copy_object(
                    key,
                    key.replace(
                        "working/monthly_historic_bookings",
                        "archive/raw/monthly_historic_bookings/{}",
                    ).format(report_date),
                    schema_json["bucket"],
                    schema_json["bucket"],
                )

                response = s3_connection.delete_objects(schema_json["bucket"], key)
                LOG.info(f"Delete response => {response}")

    LOG.info("All done :D")


if __name__ == "__main__":
    main()
