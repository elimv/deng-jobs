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

RMP_RDS_PORT = "5432"
RMP_STAGING_SCHEMA = "staging"

S3_FOLDER = "rm_platform_rds_sql_transform"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
COPY_TO_SQL = "COPY ({}) TO STDOUT DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "TRUNCATE TABLE ONLY {} CASCADE"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {}"
INSERT_QUERY_SQL = "INSERT INTO {} ({})"
DELETE_SQL = "DELETE FROM {} WHERE {} = CURRENT_DATE::DATE "
DELETE_RETENTION_SQL = "DELETE FROM {} WHERE {} < CURRENT_DATE -14 "
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"
INSERT_TABLE_LOAD_STAT_SQL = "INSERT INTO {} (SOURCE_DATASET, TARGET_TABLE, ROW_COUNT, LOAD_DATE, LOADED_AT) VALUES ('{}','{}',(SELECT COUNT(*) FROM {}), CURRENT_DATE, CURRENT_TIMESTAMP)"
execution_date = datetime.now().strftime("%Y-%m-%d")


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
    index_query = _read_file(index_query_path)
    LOG.info("Starting indexing of table... " + table_nm)
    RMP_RDS.execute(index_query)
    # LOG.info(index_query) #query-script
    LOG.info("Done indexing... " + table_nm)


def _postgres_table_vacuuming(tablespace):
    LOG.info("Vacuuming table... " + tablespace)
    RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(tablespace))
    LOG.info("Completed vacuum operations for... " + tablespace)


def _delete_local_file(path_to_file):
    if os.path.exists(path_to_file):
        os.remove(path_to_file)
    else:
        LOG.info("The file " + path_to_file + " doesn't exist...")
    LOG.info("Deleted " + path_to_file + " from local...")


def _load_file_to_s3(dir, s3_loc):
    if os.path.exists(dir) == True:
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


def _rds_sql_transform(query, staging_table, target_table):
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    LOG.info(INSERT_QUERY_SQL.format(staging_table, query))
    RMP_RDS.execute(INSERT_QUERY_SQL.format(staging_table, query))
    RMP_RDS.execute("commit;")
    LOG.info(DELETE_SQL.format(target_table, load_field))
    RMP_RDS.execute(DELETE_SQL.format(target_table, load_field))
    RMP_RDS.execute("commit;")
    LOG.info("Deleting current_date snapshot from " + target_table)
    RMP_RDS.execute(INSERT_TABLE_SQL.format(target_table, staging_table))
    RMP_RDS.execute("commit;")
    LOG.info(
        "Inserted records from RDS staging table: "
        + staging_table
        + " to RDS target table: "
        + target_table
    )
    _insert_table_load_stat_sql = INSERT_TABLE_LOAD_STAT_SQL.format(
        d_eng_monitor, source, target_table, staging_table
    )
    LOG.info("Executing... %s", _insert_table_load_stat_sql)
    RMP_RDS.execute(_insert_table_load_stat_sql)
    RMP_RDS.execute("commit;")
    LOG.info("Table load stats captured... " + str(d_eng_monitor))
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    RMP_RDS.execute(DELETE_RETENTION_SQL.format(target_table, load_field))
    RMP_RDS.execute("commit;")
    LOG.info("Deleted old records (more than 2 weeks) from target table: " + target_table)
    LOG.info("Completed updates with " + target_table)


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
    LOG.info("Executing query...")
    LOG.info(query)
    RMP_RDS.copy_expert(sql=COPY_TO_SQL.format(query), filename=file_path)
    LOG.info("CSV output generated as: " + file_path)
    _load_file_to_s3(dir=dir_path, s3_loc=s3_path)
    _delete_local_file(path_to_file=file_path)


sql_extract = [
    {
        "ref_folder": "rm_platform_occupancy_snapshots",
        "extract_sql": "rds_sql/rmp_occupancy_snapshots.sql",
        "rds_target": "rm_platform.occupancy_snapshots",
        "load_column": "snapshot_date",
        "source_dataset": "RMP-RDS flatbook - units, cities, inquiries, lease inquiries, internal holds, derived rmp active_units",
    },
    {
        "ref_folder": "rm_platform_unit_occupancy_calendar",
        "extract_sql": "rds_sql/rmp_unit_occupancy_calendar.sql",
        "rds_target": "rm_platform.unit_occupancy_calendar",
        "load_column": "data_freshness",
        "source_dataset": "RMP-RDS rm_platform.occupancy_snapshots",
    },
    {
        "ref_folder": "rm_platform_d360_occupancy",
        "extract_sql": "rds_sql/rmp_d360_occupancy.sql",
        "rds_target": "demand360.d360_occupancy",
        "load_column": "load_date",
        "source_dataset": "D360 - compset, standard; flatbook - cities, buildings ",
    },
]


for entry in sql_extract:
    LOG.info("Starting " + entry["rds_target"] + " to RDS RM-Platform, Date: " + execution_date)
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_path = entry["extract_sql"]
    query_extract = _read_file(query_path)
    namespace, table = entry["rds_target"].split(".")
    file_name = namespace + "_" + table + "_" + execution_date + ".csv"
    file_path = dir_path + "/" + file_name
    s3_folder_ref = execution_date + "/" + entry["ref_folder"]
    s3_path = S3_BUCKET + "/" + S3_FOLDER + "/" + s3_folder_ref
    s3_file_key = s3_path + "/" + file_name
    staging_tablespace = RMP_STAGING_SCHEMA + "." + table
    target_tablespace = entry["rds_target"]
    target_table_nm = target_tablespace.split(".")[-1]
    load_field = entry["load_column"]
    source = entry["source_dataset"]
    _rds_sql_transform(
        query=query_extract, staging_table=staging_tablespace, target_table=target_tablespace
    )
    _postgres_table_vacuuming(tablespace=target_tablespace)
    _postgres_table_indexing(table_nm=target_table_nm)
    _query_rds_write_to_s3(query=query_extract, s3_location=s3_file_key)
LOG.info("All Done")
