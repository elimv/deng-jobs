import fnmatch
import os
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.postgres_hook import PostgresHook
from dengbase.util import Util
from os import listdir
from os.path import exists, isfile, join

from python.utils.get_file_path import get_relative_file_path

RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_HOST = str(os.getenv("RMP_RDS_DB_HOST"))
RMP_RDS_DB = str(os.getenv("RMP_RDS_DB_NAME"))
S3_BUCKET = str(os.getenv("S3_BUCKET"))
d_eng_monitor = str(os.getenv("D_ENG_MONITOR"))

s3_hook = S3Hook()
LOG = Util.get_logger(__name__)

execution_date = datetime.now().strftime("%Y-%m-%d")
RMP_RDS_PORT = "5432"
RMP_STAGING_SCHEMA = "staging"

S3_FOLDER = "rm_platform_rds_sql_transform"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
COPY_TO_SQL = "COPY ({}) TO STDOUT DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "TRUNCATE TABLE ONLY {} CASCADE"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {}"
DELETE_CURR_DATE_SQL = "DELETE FROM {} WHERE LOAD_DATE = CURRENT_DATE "
DELETE_RETENTION_SQL = "DELETE FROM {} WHERE LOAD_DATE < CURRENT_DATE -14 "
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"
INSERT_TABLE_LOAD_STAT_SQL = "INSERT INTO {} (SOURCE_DATASET, TARGET_TABLE, ROW_COUNT, LOAD_DATE, LOADED_AT) VALUES ('{}','{}',(SELECT COUNT(*) FROM {}), CURRENT_DATE, CURRENT_TIMESTAMP)"

RMP_RDS = PostgresHook(
    login=RMP_RDS_USER,
    password=RMP_RDS_PASSWORD,
    host=RMP_RDS_HOST,
    port=RMP_RDS_PORT,
    schema=RMP_RDS_DB,
)


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


def _postgres_table_indexing(table_nm):
    index_query_path = "rds_sql/rebuild_" + table_nm + "_index.sql"
    dir_path = os.path.dirname(os.path.realpath(__file__))
    index_query = _read_file(index_query_path)
    LOG.info("Starting indexing of table... " + table_nm)
    RMP_RDS.execute(index_query)
    # LOG.info(index_query) #query-script
    LOG.info("Done indexing... " + table_nm)


def _postgres_table_vacuuming(tablespace):
    LOG.info("Vacuuming table... " + tablespace)
    RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(tablespace))
    LOG.info("Completed vacuum operations for... " + tablespace)


def move_file_to_archive_s3(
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


def _delete_local_file(path_to_file):
    if os.path.exists(path_to_file):
        os.remove(path_to_file)
    else:
        LOG.info("The file " + path_to_file + " doesn't exist...")
    LOG.info("Deleted " + path_to_file + " from local...")


def _load_file_to_s3(dir, s3_loc):
    if exists(dir) == True:
        files = [f for f in listdir(dir) if isfile(join(dir, f))]
        unique_files = list(set(files))
        for file_ in unique_files:
            if fnmatch.fnmatch(file_, "*.csv"):
                dir_file = dir + "/" + file_
                LOG.info("Working on generated file: " + dir_file)
                LOG.info("Working on S3 location s3://" + s3_loc + "/")
                LOG.info("Loading " + file_ + " to S3 location s3://" + s3_loc)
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


def _load_s3_to_rds_postgres(s3_detail, staging_table, target_table, source):
    s3_bucket = s3_detail.split("/")[0]
    s3_folder = (
        s3_detail.split("/")[1] + "/" + s3_detail.split("/")[2] + "/" + s3_detail.split("/")[3]
    )
    archived_s3_folder = (
        s3_detail.split("/")[1]
        + "/"
        + s3_detail.split("/")[2]
        + "/"
        + "archived"
        + "/"
        + s3_detail.split("/")[3]
    )
    archived_file_key = s3_hook.list_keys(s3_bucket, prefix=archived_s3_folder)
    extract_key = [s.replace("archived/", "") for s in archived_file_key]

    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated staging tables: " + staging_table)
    for file_key in s3_hook.list_keys(s3_bucket, prefix=s3_folder):
        file_name = file_key.split("/")[-1]
        file_path = os.path.dirname(os.path.realpath(file_name)) + "/" + file_name
        try:
            LOG.info(
                "Downloading " + file_name + " from S3 location s3://" + s3_bucket + "/" + s3_folder
            )
            s3_hook.download_file(
                bucket_name=s3_bucket, key=s3_folder + "/" + file_name, download_file=file_name
            )
            LOG.info("Completed download as: " + file_path)
            move_file_to_archive_s3(
                source_bucket_key=s3_folder + "/" + file_name,
                destination_bucket_keys=archived_s3_folder + "/" + file_name,
                source_bucket_name=S3_BUCKET,
                destination_bucket_name=S3_BUCKET,
            )
            LOG.info(
                "Archived processed S3 file s3://"
                + s3_folder
                + "/"
                + file_name
                + " to archive-S3 location as s3://"
                + archived_s3_folder
                + "/"
                + file_name
            )

            # RDS Postgres operations
            RMP_RDS.copy_expert(sql=COPY_FROM_SQL.format(staging_table), filename=file_path)
            RMP_RDS.execute("commit;")
            LOG.info("Completed copy of " + file_path + " to RDS staging table: " + staging_table)
            RMP_RDS.execute(DELETE_CURR_DATE_SQL.format(target_table))
            RMP_RDS.execute("commit;")
            LOG.info(
                "Deleted last synced records (CURRENT_DATE) from target table: " + target_table
            )
            RMP_RDS.execute(INSERT_TABLE_SQL.format(target_table, staging_table))
            RMP_RDS.execute("commit;")
            LOG.info(
                "Inserted records from RDS staging table: "
                + staging_table
                + " to RDS target table: "
                + target_table
            )
            insert_table_load_stat = INSERT_TABLE_LOAD_STAT_SQL.format(
                d_eng_monitor, source, target_table, staging_table
            )
            LOG.info("Executing... %s", insert_table_load_stat)
            RMP_RDS.execute(insert_table_load_stat)
            RMP_RDS.execute("commit;")
            LOG.info("Table load stats captured... " + str(d_eng_monitor))
            RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
            RMP_RDS.execute("commit;")
            LOG.info("Truncated RDS staging table: " + staging_table)
            _delete_local_file(path_to_file=file_path)
            LOG.info("Loop for next file to process... ")
        except Exception as e:
            LOG.info("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
            raise e
    LOG.info("Updates completed this run for... " + target_table)
    RMP_RDS.execute(DELETE_RETENTION_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    LOG.info("Deleted old records (CURRENT_DATE -14) from target table: " + target_table)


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
    LOG.info("Executing query... ")
    LOG.info(query)
    RMP_RDS.copy_expert(sql=COPY_TO_SQL.format(query), filename=file_path)
    LOG.info("CSV output generated as: " + file_path)
    _load_file_to_s3(dir=dir_path, s3_loc=s3_path)
    _delete_local_file(path_to_file=file_path)


sql_extract = [
    {
        "ref_folder": "rm_platform_price_reduction_1",
        "extract_sql": "rds_sql/rmp_price_reduction_1.sql",
        "rds_target": "rm_platform.price_reduction_1",
        "source_dataset": "Price Velocity Automation, Occupancy Multiplier, Occupancy Calendars, flatbook-date pricing,unit, cities, buildings ",
    },
    {
        "ref_folder": "rm_platform_hold_adjustment",
        "extract_sql": "rds_sql/rmp_hold_adjustment.sql",
        "rds_target": "rm_platform.hold_adjustment",
        "source_dataset": "Unit Occ Cal-Occ Snapshots, Availability Change Automation, flatbook datasets",
    },
]


def main():
    for entry in sql_extract:
        LOG.info("Starting " + entry["rds_target"] + " to RDS RM-Platform, Date: " + execution_date)
        query_path = entry["extract_sql"]
        query_extract = _read_file(query_path)
        namespace, table = entry["rds_target"].split(".")
        file_name = namespace + "_" + table + "_" + execution_date + ".csv"
        s3_folder_ref = execution_date + "/" + entry["ref_folder"]
        s3_path = S3_BUCKET + "/" + S3_FOLDER + "/" + s3_folder_ref
        s3_file_key = s3_path + "/" + file_name
        staging_tablespace = RMP_STAGING_SCHEMA + "." + table
        target_tablespace = entry["rds_target"]
        source = entry["source_dataset"]
        _query_rds_write_to_s3(query=query_extract, s3_location=s3_file_key)
        _load_s3_to_rds_postgres(
            s3_detail=s3_file_key,
            staging_table=staging_tablespace,
            target_table=target_tablespace,
            source=source,
        )
        _postgres_table_indexing(table_nm=table)
        _postgres_table_vacuuming(tablespace=target_tablespace)
        LOG.info("Completed updates with " + target_tablespace)
        LOG.info("All steps done... next entry...")

    LOG.info("All Done ;-)")


if __name__ == "__main__":
    main()
