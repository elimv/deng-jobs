import gzip
import jinja2
import shutil
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.postgres_hook import PostgresHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util, os, sys

from python.utils.get_file_path import get_relative_file_path

aws_creds = AwsHook().get_credentials(region_name="us-east-1")
s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
RMP_RDS_HOST = str(os.getenv("RMP_RDS_DB_HOST"))
RMP_RDS_PORT = "5432"
RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_DB = str(os.getenv("RMP_RDS_DB_NAME"))
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET = str(os.getenv("S3_BUCKET"))
S3_FOLDER = "rm_platform_snowflake_to_rds"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = "insert into {} select * from {}"
execution_date = datetime.now().strftime("%Y-%m-%d")
DELETE_CURR_DATE_SQL = "DELETE FROM {} WHERE LOAD_DATE = CURRENT_DATE "
DELETE_RETENTION_SQL = "DELETE FROM {} WHERE LOAD_DATE < CURRENT_DATE -1 "
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"
INSERT_TABLE_LOAD_STAT_SQL = "INSERT INTO {} (SOURCE_DATASET, TARGET_TABLE, ROW_COUNT, LOAD_DATE, LOADED_AT) VALUES ('{}','{}',(SELECT COUNT(*) FROM {}), CURRENT_DATE, CURRENT_TIMESTAMP)"
d_eng_monitor = str(os.getenv("D_ENG_MONITOR"))
dwh_db = str(os.getenv("DWH_DB"))
rmp_db = str(os.getenv("RMP_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="prod_repl",
    schema="flatbook_public",
)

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


def _unload_query_to_s3(
    query,
    s3_key,
    aws_key_id=aws_creds[0],
    aws_secret_key=aws_creds[1],
    aws_session_token=aws_creds[2],
):
    unload_query = """
    COPY INTO 's3://{s3_key}'
    FROM ({query})
    CREDENTIALS = (aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
    FILE_FORMAT =
            (TYPE = CSV
             ESCAPE_UNENCLOSED_FIELD = NONE
             FIELD_OPTIONALLY_ENCLOSED_BY = '\\042'
             FIELD_DELIMITER = '|')
    OVERWRITE = TRUE
    MAX_FILE_SIZE = 10000000
    HEADER = TRUE;
    """.format(
        s3_key=s3_key,
        query=query,
        aws_key_id=aws_key_id,
        aws_secret_key=aws_secret_key,
        aws_session_token=aws_session_token,
    )
    LOG.info("Executing Snowflake query unload to s3...")
    # LOG.info(unload_query)
    DWH.execute(unload_query)
    LOG.info("Unload to S3 complete: s3://" + s3_key)


def _load_s3_to_rds_postgres(s3_detail, staging_table, target_table):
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
    temp_staging_table = staging_table.split(".")[0] + "." + "stg_" + staging_table.split(".")[1]
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    RMP_RDS.execute(TRUNCATE_SQL.format(temp_staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated staging tables: " + staging_table + " and " + temp_staging_table)
    for file_key in s3_hook.list_keys(s3_bucket, prefix=s3_folder):
        file_name = file_key.split("/")[-1]
        unzipped_file_name = file_name.split(".")[0] + "." + file_name.split(".")[1]
        file_path = os.path.dirname(os.path.realpath(file_name)) + "/" + file_name
        unzipped_file_path = os.path.dirname(os.path.realpath(file_name)) + "/" + unzipped_file_name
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
            RMP_RDS.execute(INSERT_SQL.format(temp_staging_table, staging_table))
            RMP_RDS.execute("commit;")
            LOG.info(
                "Inserted records from RDS staging table: "
                + staging_table
                + " to temp-staging table: "
                + temp_staging_table
            )
            RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
            RMP_RDS.execute("commit;")
            LOG.info("Truncated RDS staging table: " + staging_table)
            _delete_local_file(path_to_file=unzipped_file_path)
            LOG.info("Loop for next file to process... ")
        except Exception as e:
            LOG.info("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
            raise e
    RMP_RDS.execute(DELETE_CURR_DATE_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    LOG.info("Deleted last synced records (CURRENT_DATE) from target table: " + target_table)
    RMP_RDS.execute(INSERT_SQL.format(target_table, temp_staging_table))
    RMP_RDS.execute("commit;")
    LOG.info(
        "Inserted records from temp-staging table: "
        + temp_staging_table
        + " to RDS target table: "
        + target_table
    )
    _insert_table_load_stat_sql_rds_rmp = INSERT_TABLE_LOAD_STAT_SQL.format(
        d_eng_monitor, entry["source_dataset"], target_table, temp_staging_table
    )
    LOG.info("Executing...  %s", _insert_table_load_stat_sql_rds_rmp)
    RMP_RDS.execute(_insert_table_load_stat_sql_rds_rmp)
    RMP_RDS.execute("commit;")
    LOG.info("Table load stats captured... " + str(d_eng_monitor))
    RMP_RDS.execute(TRUNCATE_SQL.format(temp_staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated temp-staging table: " + temp_staging_table)
    RMP_RDS.execute(DELETE_RETENTION_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    LOG.info("Deleted old records (CURRENT_DATE -2) from target table: " + target_table)
    LOG.info("Vacuuming table... " + target_table)
    RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(target_table))
    LOG.info("Completed vacuum operations for... " + target_table)
    LOG.info("Completed updates with " + target_table)


# row count check for table availability
count_airdna_properties_new_latest = DWH.execute(
    """select count(*) as count from dwh.airdna.daily_properties_new_latest"""
)
airdna_properties_new_latest_count = count_airdna_properties_new_latest.fetchone()
count_airdna_properties = DWH.execute(
    """select count(*) as count from dwh.airdna.daily_properties"""
)
airdna_properties_count = count_airdna_properties.fetchone()
count_airdna_calendars = DWH.execute(
    """select count(*) as count from dwh.airdna.daily_calendars_new_latest"""
)
airdna_calendars_count = count_airdna_calendars.fetchone()
count_airdna_historic_bookings = DWH.execute(
    """select count(*) as count from dwh.airdna.historic_bookings"""
)
airdna_historic_bookings_count = count_airdna_historic_bookings.fetchone()
count_flatbook_cities = DWH.execute(
    """select count(*) as count from prod_repl.flatbook_public.cities"""
)
flatbook_cities_count = count_flatbook_cities.fetchone()
record_count_check = (
    airdna_properties_new_latest_count[0]
    * airdna_properties_count[0]
    * flatbook_cities_count[0]
    * airdna_calendars_count[0]
    * airdna_historic_bookings_count[0]
)

sql_extract = [
    {
        "ref_folder": "rm_platform_yoy_airdna_occupancy_change",
        "extract_sql": "snowflake_sql/rm_platform_yoy_airdna_occupancy_change.sql",
        "rds_target": "rm_platform.yoy_airdna_occupancy_change",
        "source_dataset": "airdna - daily calendars, properties, historic bookings; flatbook - cities",
    }
]

if record_count_check == 0:
    LOG.info("Source table blank...")
    LOG.info("Skipping table update steps...")
else:
    for entry in sql_extract:
        LOG.info("Starting " + entry["rds_target"] + " to RDS RM-Platform, Date: " + execution_date)
        s3_folder_ref = execution_date + "/" + entry["ref_folder"]
        s3_path = S3_BUCKET + "/" + S3_FOLDER + "/" + s3_folder_ref
        namespace, table = entry["rds_target"].split(".")
        query_path = entry["extract_sql"]
        dir_path = os.path.dirname(os.path.realpath(__file__))
        query_extract = jinja2.Template(_read_file(query_path)).render(
            dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
        )
        file_name = namespace + "_" + table + "_" + execution_date
        staging_tablespace = RMP_STAGING_SCHEMA + "." + table
        target_tablespace = entry["rds_target"]
        file_path = dir_path + "/" + file_name
        s3_file_key = s3_path + "/" + file_name
        _unload_query_to_s3(query=query_extract, s3_key=s3_file_key)
        _load_s3_to_rds_postgres(
            s3_detail=s3_file_key, staging_table=staging_tablespace, target_table=target_tablespace
        )
    dir_path = os.path.dirname(os.path.realpath(__file__))
    index_query_path = "snowflake_sql/rebuild_yoy_airdna_occupancy_change_index.sql"
    index_query = _read_file(index_query_path)
    LOG.info("Starting indexing of tables...")
    RMP_RDS.execute(index_query)
    LOG.info("Completed table indexing...")
    LOG.info("All Done")
