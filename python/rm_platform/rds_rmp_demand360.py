import gzip
import shutil
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.postgres_hook import PostgresHook
from dengbase.util import Util, os, sys

from python.utils.get_file_path import get_relative_file_path

aws_creds = AwsHook().get_credentials(region_name="us-east-1")
s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
RMP_RDS_HOST_PROD = "sonder-pricing-production.cuvrzqaoldzk.us-east-1.rds.amazonaws.com"
RMP_RDS_PORT = "5432"
RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_DB_PROD = "sonder_pricing_production"
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET = "sonder-datalake-prod"
S3_FOLDER = "demand360"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER ',' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = (
    "insert into {} select *,'{}' as file_ref_datetime_str, current_date as dw_load_date from {}"
)
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"
INSERT_TABLE_LOAD_STAT_SQL = "INSERT INTO RM_PLATFORM.TABLE_LOAD_STAT (SOURCE_DATASET, TARGET_TABLE, ROW_COUNT, LOAD_DATE, LOADED_AT) VALUES ('{}','{}',(SELECT COUNT(*) FROM {}), CURRENT_DATE, CURRENT_TIMESTAMP)"
execution_date = datetime.now().strftime("%Y-%m-%d")

RMP_RDS = PostgresHook(
    login=RMP_RDS_USER,
    password=RMP_RDS_PASSWORD,
    host=RMP_RDS_HOST_PROD,
    port=RMP_RDS_PORT,
    schema=RMP_RDS_DB_PROD,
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


def _decompress_gz_file(path_to_file):
    decompressed_file = path_to_file.split(".")[0] + "." + path_to_file.split(".")[1]
    with gzip.open(path_to_file, "rb") as file_in:
        with open(decompressed_file, "wb") as file_out:
            shutil.copyfileobj(file_in, file_out)
    LOG.info("Extracted " + decompressed_file + " from " + path_to_file)


def copy_file_to_archive_s3(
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
    return response


def _load_s3_to_rds_postgres(s3_detail, staging_table, target_table):
    s3_bucket = s3_detail.split("/")[0]
    s3_folder = s3_detail.split("/")[1] + "/" + s3_detail.split("/")[2]
    archived_s3_folder = (
        "rmp_rds_d360_archive"
        + "/"
        + execution_date
        + "/"
        + s3_detail.split("/")[1]
        + "/"
        + s3_detail.split("/")[2]
    )
    main_archived_s3_folder = "archived_demand360" + "/" + s3_detail.split("/")[2]
    archived_file_key = s3_hook.list_keys(s3_bucket, prefix=main_archived_s3_folder)
    extract_key = [s.replace("archived_", "") for s in archived_file_key]

    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated staging tables: " + staging_table)
    for file_key in s3_hook.list_keys(s3_bucket, prefix=s3_folder):
        # process csv.gz files alone
        if not file_key.endswith(".csv.gz"):
            LOG.info(file_key + " doesn't end with .csv.gz Skipping")
            continue
        LOG.info(file_key)
        file_name = file_key.split("/")[-1]
        LOG.info(file_name)

        # get file_ref_datetime_str value from file_name
        if file_name.split(".")[0].split("_")[-1] == "compchg":
            file_ref_datetime_str = file_name.split("_")[-3] + "_" + file_name.split("_")[-2]
        else:
            file_ref_datetime_str = (
                file_name.split("_")[-2] + "_" + file_name.split("_")[-1].split(".")[0]
            )
        LOG.info("file name identifier... " + file_ref_datetime_str)
        unzipped_file_name = file_name.split(".")[0] + "." + file_name.split(".")[1]
        file_path = os.path.dirname(os.path.realpath(file_name)) + "/" + file_name
        unzipped_file_path = os.path.dirname(os.path.realpath(file_name)) + "/" + unzipped_file_name

        # check for bucket-table mapping i.e. standard_h files shouldn't load into standard table
        if file_key.split("/")[1] == target_table.split(".")[-1]:
            LOG.info(
                "file key-bucket... "
                + file_key.split("/")[1]
                + " matches target table "
                + target_table
                + " ...proceeding as..."
            )
            try:
                # check for file name in archive path
                if file_key in extract_key:
                    LOG.info(
                        "file "
                        + file_name
                        + " exists in S3-archive location s3://"
                        + s3_bucket
                        + "/"
                        + main_archived_s3_folder
                        + "/"
                        + file_name
                    )
                    LOG.info(
                        "Skipped processing "
                        + file_name
                        + "...skipping... proceed to process next file"
                    )
                    continue
                LOG.info(
                    "Downloading "
                    + file_name
                    + " from S3 location s3://"
                    + s3_bucket
                    + "/"
                    + s3_folder
                )
                s3_hook.download_file(
                    bucket_name=s3_bucket, key=s3_folder + "/" + file_name, download_file=file_name
                )
                LOG.info("Completed download as: " + file_path)
                copy_file_to_archive_s3(
                    source_bucket_key=s3_folder + "/" + file_name,
                    destination_bucket_keys=archived_s3_folder + "/" + file_name,
                    source_bucket_name=S3_BUCKET,
                    destination_bucket_name=S3_BUCKET,
                )
                LOG.info(
                    "Archived processed S3 file s3://"
                    + s3_bucket
                    + "/"
                    + s3_folder
                    + "/"
                    + file_name
                    + " to archive-S3 location as s3://"
                    + s3_bucket
                    + "/"
                    + archived_s3_folder
                    + "/"
                    + file_name
                )
                _decompress_gz_file(path_to_file=file_path)
                _delete_local_file(path_to_file=file_path)

                # RDS Postgres operations
                RMP_RDS.copy_expert(
                    sql=COPY_FROM_SQL.format(staging_table), filename=unzipped_file_path
                )
                LOG.info(
                    "Completed copy of "
                    + unzipped_file_path
                    + " to RDS staging table: "
                    + staging_table
                )
                RMP_RDS.execute("commit;")
                LOG.info(
                    "Executing... "
                    + INSERT_SQL.format(target_table, file_ref_datetime_str, staging_table)
                )
                RMP_RDS.execute(
                    INSERT_SQL.format(target_table, file_ref_datetime_str, staging_table)
                )
                RMP_RDS.execute("commit;")
                LOG.info(
                    "Inserted records from RDS staging table: "
                    + staging_table
                    + " to RDS target table: "
                    + target_table
                )
                LOG.info(
                    "Executing... "
                    + INSERT_TABLE_LOAD_STAT_SQL.format(
                        entry["rds_target"], target_table, staging_table
                    )
                )
                RMP_RDS.execute(
                    INSERT_TABLE_LOAD_STAT_SQL.format(
                        entry["rds_target"], target_table, staging_table
                    )
                )
                RMP_RDS.execute("commit;")
                LOG.info("Table load stats captured...")
                RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
                RMP_RDS.execute("commit;")
                LOG.info("Truncated RDS staging table: " + staging_table)
                _delete_local_file(path_to_file=unzipped_file_path)
                LOG.info("Loop for next file to process... ")
            except Exception as e:
                LOG.info("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
                raise e
            LOG.info("Vacuuming table... " + target_table)
            RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(target_table))
            LOG.info("Completed vacuum operations for... " + target_table)
            LOG.info("Completed updates with " + target_table)
        else:
            LOG.info(
                "file key-bucket... "
                + file_key.split("/")[1]
                + " doesn't match target table... "
                + target_table
            )


table_to_sync = [
    {"ref_folder": "capacity", "rds_target": "demand360.capacity"},
    {"ref_folder": "compset", "rds_target": "demand360.compset"},
    {"ref_folder": "file_group", "rds_target": "demand360.file_group"},
    {"ref_folder": "file_group_h", "rds_target": "demand360.file_group_h"},
    {"ref_folder": "standard", "rds_target": "demand360.standard"},
    {"ref_folder": "standard_h", "rds_target": "demand360.standard_h"},
    {"ref_folder": "file_group_compchg", "rds_target": "demand360.file_group_compchg"},
    {"ref_folder": "file_group_h_compchg", "rds_target": "demand360.file_group_h_compchg"},
    {"ref_folder": "standard_compchg", "rds_target": "demand360.standard_compchg"},
    {"ref_folder": "standard_h_compchg", "rds_target": "demand360.standard_h_compchg"},
]

for entry in table_to_sync:
    LOG.info(
        "Starting sync of " + entry["rds_target"] + " to RDS RM-Platform, Date: " + execution_date
    )
    s3_folder_ref = S3_FOLDER + "/" + entry["ref_folder"]
    s3_path = S3_BUCKET + "/" + s3_folder_ref
    namespace, table = entry["rds_target"].split(".")
    dir_path = os.path.dirname(os.path.realpath(__file__))
    staging_tablespace = RMP_STAGING_SCHEMA + "." + table
    target_tablespace = entry["rds_target"]

    LOG.info("Working on schema: " + namespace)
    LOG.info("Working on table: " + table)

    _load_s3_to_rds_postgres(
        s3_detail=s3_path, staging_table=staging_tablespace, target_table=target_tablespace
    )

index_query_path = "snowflake_sql/rebuild_demand360_index.sql"
index_query = _read_file(index_query_path)
LOG.info("Starting indexing of tables...")
RMP_RDS.execute(index_query)
LOG.info("Completed table indexing...")
LOG.info("All Done")
