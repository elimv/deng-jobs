import fnmatch
import json
import os
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.postgres_hook import PostgresHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from os import listdir
from os.path import isfile, join

from python.utils.get_file_path import get_relative_file_path

s3_hook = S3Hook()
aws_creds = AwsHook().get_credentials(region_name="us-east-1")
LOG = Util.get_logger(__name__)
RMP_RDS_HOST = str(os.getenv("RMP_RDS_DB_HOST"))
RMP_RDS_PORT = "5432"
RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_DB = str(os.getenv("RMP_RDS_DB_NAME"))
RMP_SCHEMA = "RM_PLATFORM"
SF_SYNC_SCHEMA = "RDS_SYNC"
SF_STAGING_DB = str(os.getenv("STAGING_DB_RMP"))
SF_TARGET_DB = str(os.getenv("RMP_DB"))
S3_BUCKET = str(os.getenv("S3_BUCKET"))
S3_FOLDER = "rm_platform_rds_to_snowflake"
COPY_TO_SQL = "COPY ({}) TO STDOUT DELIMITER ',' CSV HEADER"
TRUNCATE_SQL = "TRUNCATE TABLE {}"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {}"
DELETE_CURR_DATE_SQL = "DELETE FROM {} WHERE {} = CURRENT_DATE"
execution_date = datetime.now().strftime("%Y-%m-%d")
rmp_db = str(os.getenv("RMP_DB"))
GRANT_SQL_RO_GENERAL = "GRANT SELECT ON ALL TABLES IN SCHEMA {}.{} TO ROLE READONLY_GENERAL"


RMP_RDS = PostgresHook(
    login=RMP_RDS_USER,
    password=RMP_RDS_PASSWORD,
    host=RMP_RDS_HOST,
    port=RMP_RDS_PORT,
    schema=RMP_RDS_DB,
)

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database=rmp_db,
    schema="rds_sync",
)


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


def _delete_local_file(path_to_file):
    if os.path.exists(path_to_file):
        os.remove(path_to_file)
    else:
        LOG.info("The file " + path_to_file + " doesn't exist...")
    LOG.info("Deleted " + path_to_file + " from local...")


def _load_file_to_s3(dir, s3_loc):
    if os.path.exists(dir):
        files = [f for f in listdir(dir) if isfile(join(dir, f))]
        unique_files = list(set(files))
        for file_ in unique_files:
            if fnmatch.fnmatch(file_, "*.csv"):
                dir_file = dir + "/" + file_
                LOG.info("Working on generated file: " + dir_file)
                LOG.info("Working on S3 location s3://" + s3_loc + "/")
                s3_hook.load_file(
                    dir_file,
                    s3_loc.split("/")[1]
                    + "/"
                    + s3_loc.split("/")[2]
                    + "/"
                    + s3_loc.split("/")[3]
                    + "/"
                    + file_,
                    bucket_name=s3_loc.split("/")[0],
                    replace=True,
                )
                LOG.info(
                    "Output file generated : "
                    + dir_file
                    + " loaded to S3 location s3://"
                    + s3_loc
                    + "/"
                    + file_
                )
            else:
                continue
    else:
        LOG.info("Error: Directory path missing... DEBUG/FIX ASAP !!")


def _move_file_to_archive_s3(
    source_bucket_key,
    destination_bucket_keys,
    source_bucket_name=None,
    destination_bucket_name=None,
    source_version_id=None,
):
    if not isinstance(destination_bucket_keys, list):
        destination_bucket_keys = [destination_bucket_keys]
    for destination_bucket_key in destination_bucket_keys:
        LOG.info(
            "Working on source_key: s3://{}/{} and destination_key: s3://{}/{}".format(
                source_bucket_name,
                source_bucket_key,
                destination_bucket_name,
                destination_bucket_key,
            )
        )
        response = s3_hook.copy_object(
            source_bucket_key, destination_bucket_key, source_bucket_name, destination_bucket_name
        )

        if response["ResponseMetadata"]["HTTPStatusCode"] != 200:
            LOG.info("Error in s3 copy... fix/debug... ")
        else:
            LOG.info(
                "Copied s3://{}/{} to s3://{}/{}".format(
                    source_bucket_name,
                    source_bucket_key,
                    destination_bucket_name,
                    destination_bucket_key,
                )
            )

    response = s3_hook.delete_objects(source_bucket_name, source_bucket_key)
    LOG.info("Deleted source_key: s3://{}/{}".format(source_bucket_name, source_bucket_key))
    return response


def _query_rds_write_to_s3(query, s3_location):
    dir_path = os.path.dirname(os.path.realpath(__file__))
    file_name = s3_location.split("/")[-1]
    file_path = dir_path + "/" + file_name
    s3_path = (
        s3_location.split("/")[0]
        + "/"
        + s3_location.split("/")[1]
        + "/"
        + s3_location.split("/")[2]
        + "/"
        + s3_location.split("/")[3]
    )
    LOG.info("Executing latest (or max_date) records query...")
    # LOG.info(query)
    RMP_RDS.copy_expert(sql=COPY_TO_SQL.format(query), filename=file_path)
    LOG.info("CSV output generated as: " + file_path)
    _load_file_to_s3(dir=dir_path, s3_loc=s3_path)
    _delete_local_file(path_to_file=file_path)


def _s3_to_snowflake(db_env, s3_location, column_nm, schema_table_nm):
    s3_bucket = s3_location.split("/")[0]
    s3_folder = (
        s3_location.split("/")[1]
        + "/"
        + s3_location.split("/")[2]
        + "/"
        + s3_location.split("/")[3]
    )
    file_name = s3_location.split("/")[-1]
    archived_s3_folder = (
        s3_location.split("/")[1]
        + "/"
        + s3_location.split("/")[2]
        + "/"
        + "archived"
        + "/"
        + s3_location.split("/")[3]
    )
    staging_table = SF_STAGING_DB + "." + schema_table_nm
    target_table = SF_TARGET_DB + "." + schema_table_nm
    truncate_table_sql = TRUNCATE_SQL.format(staging_table.upper())
    LOG.info("Executing...  %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated staging table: " + staging_table.upper())
    DWH.load_csv_from_s3(
        table_schema=db_env,
        s3_bucket=s3_bucket,
        s3_key=s3_folder + "/" + file_name,
        aws_key_id=aws_creds[0],
        aws_secret_key=aws_creds[1],
        aws_session_token=aws_creds[2],
        compression="NONE",
    )
    LOG.info("Staging table loaded... " + staging_table.upper())
    delete_curr_date_sql = DELETE_CURR_DATE_SQL.format(target_table.upper(), column_nm.upper())
    LOG.info("Deleting CURRENT DATE records...  %s", delete_curr_date_sql)
    DWH.execute(delete_curr_date_sql)
    insert_table_sql = INSERT_TABLE_SQL.format(target_table.upper(), staging_table.upper())
    LOG.info("Executing...  %s", insert_table_sql)
    DWH.execute(insert_table_sql)
    LOG.info("Target table " + target_table.upper() + " loaded...")
    LOG.info("Archiving processed s3 file... " + s3_bucket + "/" + s3_folder + "/" + file_name)
    _move_file_to_archive_s3(
        source_bucket_key=s3_folder + "/" + file_name,
        destination_bucket_keys=archived_s3_folder + "/" + file_name,
        source_bucket_name=s3_bucket,
        destination_bucket_name=s3_bucket,
    )
    LOG.info(
        "Archived file in S3 as s3://" + s3_bucket + "/" + archived_s3_folder + "/" + file_name
    )
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated staging table: " + staging_table.upper())


sql_extract = [
    {
        "ref_folder": "rds_snowflake_sync_active_units",
        "extract_sql": "rds_sql/rds_snowflake_active_units.sql",
        "schema": "rds_sql/schemas/active_units.json",
        "rds_source": "rm_platform.active_units",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_airdna_cities",
        "extract_sql": "rds_sql/rds_snowflake_airdna_cities.sql",
        "schema": "rds_sql/schemas/airdna_cities.json",
        "rds_source": "rm_platform.airdna_cities",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_d360_occupancy",
        "extract_sql": "rds_sql/rds_snowflake_d360_occupancy.sql",
        "schema": "rds_sql/schemas/d360_occupancy.json",
        "rds_source": "demand360.d360_occupancy",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_occupancy_snapshots",
        "extract_sql": "rds_sql/rds_snowflake_occupancy_snapshots.sql",
        "schema": "rds_sql/schemas/occupancy_snapshots.json",
        "rds_source": "rm_platform.occupancy_snapshots",
        "load_column": "snapshot_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_unit_occupancy_calendar",
        "extract_sql": "rds_sql/rds_snowflake_unit_occupancy_calendar.sql",
        "schema": "rds_sql/schemas/unit_occupancy_calendar.json",
        "rds_source": "rm_platform.unit_occupancy_calendar",
        "load_column": "data_freshness",
    },
    {
        "ref_folder": "rds_snowflake_sync_small_segment_ltr_price_changes",
        "extract_sql": "rds_sql/rds_snowflake_small_segment_ltr_price_changes.sql",
        "schema": "rds_sql/schemas/small_segment_ltr_price_changes.json",
        "rds_source": "rm_platform.small_segment_ltr_price_changes",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_price_reduction",
        "extract_sql": "rds_sql/rds_snowflake_price_reduction.sql",
        "schema": "rds_sql/schemas/price_reduction.json",
        "rds_source": "rm_platform.price_reduction_1",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_hold_adjustment",
        "extract_sql": "rds_sql/rds_snowflake_hold_adjustment.sql",
        "schema": "rds_sql/schemas/hold_adjustment.json",
        "rds_source": "rm_platform.hold_adjustment",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_rates",
        "extract_sql": "rds_sql/rds_public_rates.sql",
        "schema": "rds_sql/schemas/rates.json",
        "rds_source": "public.rates",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_rate_capabilities",
        "extract_sql": "rds_sql/rds_public_rate_capabilities.sql",
        "schema": "rds_sql/schemas/rate_capabilities.json",
        "rds_source": "public.rate_capabilities",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_collection_channel_rates",
        "extract_sql": "rds_sql/rds_public_collection_channel_rates.sql",
        "schema": "rds_sql/schemas/collection_channel_rates.json",
        "rds_source": "public.collection_channel_rates",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_table_load_stat_rmp",
        "extract_sql": "rds_sql/rds_snowflake_rmp_table_load_stats.sql",
        "schema": "rds_sql/schemas/table_load_stat.json",
        "rds_source": "rm_platform.table_load_stat",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_price_adjustments",
        "extract_sql": "rds_sql/rds_arm_price_adjustments.sql",
        "schema": "rds_sql/schemas/price_adjustments.json",
        "rds_source": "public.price_adjustments",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_los_price_adjustments",
        "extract_sql": "rds_sql/rds_arm_los_price_adjustments.sql",
        "schema": "rds_sql/schemas/los_price_adjustments.json",
        "rds_source": "public.los_price_adjustments",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_adjustment_strategy",
        "extract_sql": "rds_sql/rds_public_adjustment_strategy.sql",
        "schema": "rds_sql/schemas/adjustment_strategy.json",
        "rds_source": "public.adjustment_strategy",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_flex_rules",
        "extract_sql": "rds_sql/rds_public_flex_rules.sql",
        "schema": "rds_sql/schemas/flex_rules.json",
        "rds_source": "public.flex_rules",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_rule_flippers",
        "extract_sql": "rds_sql/rds_public_rule_flippers.sql",
        "schema": "rds_sql/schemas/rule_flippers.json",
        "rds_source": "public.rule_flippers",
        "load_column": "load_date",
    },
    {
        "ref_folder": "rds_snowflake_sync_fplos_logs",
        "extract_sql": "rds_sql/rds_public_fplos_logs.sql",
        "schema": "rds_sql/schemas/fplos_logs.json",
        "rds_source": "public.fplos_logs",
        "load_column": "load_date",
    },
]


def main():
    for entry in sql_extract:
        LOG.info(
            "Starting snapshot sync for date: "
            + execution_date
            + " of "
            + entry["rds_source"]
            + " from RDS to Snowflake "
            + SF_TARGET_DB
            + "."
            + SF_SYNC_SCHEMA
            + "."
            + str(entry["rds_source"].split(".")[-1].upper())
        )
        query_path = entry["extract_sql"]
        query_extract = _read_file(query_path)
        schema_path = entry["schema"]
        schema = json.loads(_read_file(schema_path))  # dict datatype
        namespace, table = entry["rds_source"].split(".")
        target_tablespace = SF_SYNC_SCHEMA + "." + table
        load_field = entry["load_column"]
        file_name = namespace + "_" + table + "_" + execution_date + ".csv"
        s3_folder_ref = execution_date + "/" + entry["ref_folder"]
        s3_path = S3_BUCKET + "/" + S3_FOLDER + "/" + s3_folder_ref
        s3_file_key = s3_path + "/" + file_name
        schema["database"] = SF_STAGING_DB
        _query_rds_write_to_s3(query=query_extract, s3_location=s3_file_key)
        _s3_to_snowflake(
            db_env=schema,
            s3_location=s3_file_key,
            column_nm=load_field,
            schema_table_nm=target_tablespace,
        )
        LOG.info("Next dataset...")
    DWH.execute(GRANT_SQL_RO_GENERAL.format(SF_TARGET_DB, RMP_SCHEMA))
    LOG.info("All Done")


if __name__ == "__main__":
    main()
