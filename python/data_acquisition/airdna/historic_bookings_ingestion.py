import copy
import json
from botocore.credentials import ReadOnlyCredentials
from collections import defaultdict
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util, os
from jinja2 import Template
from pathlib import Path
from typing import Any, Dict, List

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

# get from deng-base
LOG = Util.get_logger(__name__)
# LOG.setLevel(logging.DEBUG)

SNOWFLAKE_CSV_DATA_FILE_FORMAT = """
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
   ENCODING = 'UTF8'
"""

STORAGE_INTEGRATION = "snowflake_s3"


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


EXECUTION_TASKS = [{"schema": "schemas/historic_bookings.json"}]


def main():
    snowflake_connection = connect_to_snowflake()

    for task in EXECUTION_TASKS:
        table_schema_path = task["schema"]
        schema_file_path = get_relative_file_path(table_schema_path, __file__)
        schema = _read_schema(schema_file_path)
        file_list = _get_file_list_from_s3(schema)

        if not file_list:
            LOG.info("No files to ingest")
            return

        # schema used to store raw data
        raw_data_schema = {
            "database": schema["database"],
            "schema": schema["staging_schema"],
            "tablename": schema["staging_table_name"],
            "columns": schema["raw_columns"],
        }

        # temp schema used to store a clone of final table
        prepared_data_schema = copy.deepcopy(raw_data_schema)
        prepared_data_schema["tablename"] = schema["tablename"] + "_clone"

        LOG.info("Staging= %s", Util.pretty(json.dumps(raw_data_schema)))
        LOG.info("Cloned = %s", Util.pretty(json.dumps(prepared_data_schema)))

        _create_clone_of_database_table(
            snowflake_connection, source_schema=schema, target_schema=prepared_data_schema
        )
        _ingest_data(file_list, snowflake_connection, raw_data_schema, schema, prepared_data_schema)
        _deduplicate_data(snowflake_connection, raw_data_schema, schema, prepared_data_schema)

        _move_s3_files_to_archive_folder(file_list, bucket=schema["bucket"])

    LOG.info("All done :D")


def connect_to_snowflake() -> SonderSnowflake:
    snowflake_default_config = get_snowflake_default_config()
    snowflake_connection = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="data_etl",
        database=dest_database,
        account=snowflake_default_config.account,
        role=snowflake_default_config.role,
        schema=snowflake_default_config.schema,
    )
    return snowflake_connection


def _read_schema(schema_file_path: Path) -> Dict[str, Any]:
    with open(schema_file_path) as f:
        contents = f.read()
    template = Template(contents)
    schema_json_string = template.render(dest_database=dest_database, s3_bucket=s3_bucket)
    schema = json.loads(schema_json_string)
    return schema


def _get_file_list_from_s3(schema: Dict[str, Any]) -> Dict[str, List[str]]:
    """Get a list of files in S3 grouped into a dictionary by report date

    :param schema: A dictionary describing the schema of the historic_bookings table
    :return: A dictionary mapping AirDNA report dates to lists of corresponding files in S3
    """
    s3_connection = S3Hook()
    s3_keys = s3_connection.list_keys(schema["bucket"], prefix=schema["key_prefix"])

    file_list = defaultdict(list)
    for s3_key in s3_keys:
        if not s3_key.endswith(".csv"):
            LOG.info("%s doesn't end with .csv. Skipping", s3_key)
            continue

        report_date = s3_key.split("_")[-1].split(".")[0]

        file_list[report_date].append(s3_key)
    return file_list


def _create_clone_of_database_table(
    snowflake_connection: SonderSnowflake,
    source_schema: Dict[str, Any],
    target_schema: Dict[str, Any],
) -> None:
    # clone the prod table into the staging schema
    sql_drop = "drop table if exists {target_database}.{target_schema}.{target_tablename}".format(
        target_database=target_schema["database"],
        target_schema=target_schema["schema"],
        target_tablename=target_schema["tablename"],
    )
    LOG.info("Prepare to clone prod table to staging schema \n===> %s", sql_drop)
    snowflake_connection.execute(sql_drop)

    sql_clone = (
        "create table {target_database}.{target_schema}.{target_tablename} "
        "clone {source_database}.{source_schema}.{source_tablename} copy grants ".format(
            target_database=target_schema["database"],
            target_schema=target_schema["schema"],
            target_tablename=target_schema["tablename"],
            source_database=source_schema["database"],
            source_schema=source_schema["schema"],
            source_tablename=source_schema["tablename"],
        )
    )
    LOG.info("Clone prod table to staging schema \n===> %s", sql_clone)
    snowflake_connection.execute(sql_clone)


def _ingest_data(
    file_list: Dict[str, List[str]],
    snowflake_connection: SonderSnowflake,
    raw_data_schema: Dict[str, Any],
    schema: Dict[str, Any],
    prepared_data_schema: Dict[str, Any],
) -> None:

    for report_date, s3_keys in file_list.items():
        _create_fresh_table_for_raw_data(snowflake_connection, raw_data_schema)

        # loop through all the files and ingest into the staging table.
        # first truncate the staging table
        LOG.info("Report date %s", report_date)
        for key in s3_keys:
            try:
                # upload the files into relevant staging table w/ out the report_date column

                snowflake_connection.load_csv_from_s3(
                    raw_data_schema,
                    s3_bucket=schema["bucket"],
                    s3_key=key,
                    storage_integration_name=STORAGE_INTEGRATION,
                    file_format=SNOWFLAKE_CSV_DATA_FILE_FORMAT,
                    compression="AUTO",
                    date_format="'YYYY-MM-DD'",
                    time_format="AUTO",
                    addl_file_format="",
                )
                LOG.info("loaded file %s", key)

            except Exception as exc:
                # copy the file to the failed directory
                LOG.warning(f"Ignoring exception: {str(exc)}")
                pass

        try:
            sql = (
                "alter table {database}.{schemaname}.{tablename} "
                "add column report_date varchar(64) default '{report_date}' ".format(
                    database=raw_data_schema["database"],
                    schemaname=raw_data_schema["schema"],
                    tablename=raw_data_schema["tablename"],
                    report_date=report_date,
                )
            )

            # add report_date column to the staging table.
            LOG.info("Append report date to raw data table \n===> %s", sql)
            snowflake_connection.execute(sql)

            # insert data
            sql_insert = """
                 insert into {database}.{schema}.{table}
                     select * from {database}.{raw_data_schema}.{raw_data_table}
                 ;
                 """.format(
                database=prepared_data_schema["database"],
                schema=prepared_data_schema["schema"],
                table=prepared_data_schema["tablename"],
                raw_data_schema=raw_data_schema["schema"],
                raw_data_table=raw_data_schema["tablename"],
            )

            snowflake_connection.execute(sql_insert)

            LOG.info("Insert data into table of prepared data: \n===>%s", sql_insert)

        except Exception as exc:
            # drop the intermediate (prepared_data) table and raise and error to
            # abort ingestion
            sql_drop_table = "drop table if exists {database}.{schema}.{table}".format(
                database=prepared_data_schema["database"],
                schema=prepared_data_schema["schema"],
                table=prepared_data_schema["tablename"],
            )
            snowflake_connection.execute(sql_drop_table)

            raise exc


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_creds: ReadOnlyCredentials = AwsHook().get_credentials(region_name="us-east-1")
    # print out to double check in staging
    LOG.info(
        f"Aws key {aws_creds.access_key}, "
        f"secret key {aws_creds.secret_key}, "
        f"token {aws_creds.token}"
    )
    return aws_creds


def _create_fresh_table_for_raw_data(
    snowflake_connection: SonderSnowflake, raw_data_schema: Dict[str, Any]
) -> None:
    """Drop the current staging table, if it exists, and create a new one"""
    sql_drop_table = "drop table if exists {database}.{schema}.{table}".format(
        database=raw_data_schema["database"],
        schema=raw_data_schema["schema"],
        table=raw_data_schema["tablename"],
    )
    LOG.info("Always start with a clean staging table \n===>%s", sql_drop_table)
    snowflake_connection.execute(sql_drop_table)
    snowflake_connection.create_table(raw_data_schema, "")


def _deduplicate_data(snowflake_connection, staging_schema, schema_json, final_table_clone):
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

    sql_insert = """
        insert into IDENTIFIER('{database}.{schema}.historic_bookings_dedup')
          (select property_id
                , target_date
                , status
                , booked_date
                , price_usd
                , price_native
                , currency_native
                , reservation_id
                , report_date
             from (select *
                        , row_number() over (
                            partition by property_id, target_date order by report_date desc
                          )
                 as rn
                     from TABLE('{database}.{staging_schema}.{tablename}'))
             where rn = 1)""".format(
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


def _move_s3_files_to_archive_folder(file_list: Dict[str, List[str]], bucket: str) -> None:
    s3_connection = S3Hook()

    for report_date, s3_keys in file_list.items():
        for key in s3_keys:
            destination = key.replace(
                "working/monthly_historic_bookings",
                f"archive/raw/monthly_historic_bookings/{report_date}",
            )
            s3_connection.copy_object(key, destination, bucket, bucket)

            response = s3_connection.delete_objects(bucket, key)
            LOG.info(f"Delete response => {response}")


if __name__ == "__main__":
    main()
