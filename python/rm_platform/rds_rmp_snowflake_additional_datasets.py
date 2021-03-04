import gzip
import jinja2
import shutil
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.postgres_hook import PostgresHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util, os

from python.utils.get_file_path import get_relative_file_path

aws_creds = AwsHook().get_credentials(region_name="us-east-1")
s3_hook = S3Hook()
LOG = Util.get_logger(__name__)
RMP_RDS_HOST = str(os.getenv("RMP_RDS_DB_HOST"))
RMP_RDS_DB = str(os.getenv("RMP_RDS_DB_NAME"))
RMP_RDS_USER = os.environ["PRICING_DB_USER"]
RMP_RDS_PASSWORD = os.environ["PRICING_DB_PASSWORD"]
RMP_RDS_PORT = "5432"
RMP_STAGING_SCHEMA = "staging"
S3_BUCKET = str(os.getenv("S3_BUCKET"))
S3_FOLDER = "rm_platform_snowflake_to_rds"
COPY_FROM_SQL = "COPY {} FROM STDIN DELIMITER '|' CSV HEADER"
TRUNCATE_SQL = "truncate table only {} cascade"
INSERT_SQL = "insert into {} select * from {}"
VACUUM_ANALYZE_SQL = "VACUUM ANALYZE {}"
INSERT_TABLE_LOAD_STAT_SQL = """INSERT INTO {} (SOURCE_DATASET, TARGET_TABLE, ROW_COUNT,
                                LOAD_DATE, LOADED_AT) VALUES ('{}','{}',(SELECT COUNT(*) FROM {}),
                                 CURRENT_DATE, CURRENT_TIMESTAMP)"""
execution_date = datetime.now().strftime("%Y-%m-%d")
d_eng_monitor = str(os.getenv("D_ENG_MONITOR"))
dwh_db = str(os.getenv("DWH_DB"))
rmp_db = str(os.getenv("RMP_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))
sf_db = rmp_db + "; " + dwh_db + "; " + prod_repl_db + "; "

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="dwh",
    schema="rategain",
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
    CREDENTIALS =
    (aws_key_id='{aws_key_id}' aws_secret_key='{aws_secret_key}' aws_token='{aws_session_token}')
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


def _load_s3_to_rds_postgres(s3_detail, staging_table, target_table, d_eng_monitor_var):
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
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated staging table: " + staging_table)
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
            _delete_local_file(path_to_file=unzipped_file_path)
            LOG.info("Loop for next file to process... ")
        except Exception as e:
            LOG.info("Something bad/unexpected happened... DEBUG, FIX ASAP !!")
            raise e
    RMP_RDS.execute(TRUNCATE_SQL.format(target_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated target table: " + target_table)
    RMP_RDS.execute(INSERT_SQL.format(target_table, staging_table))
    RMP_RDS.execute("commit;")
    LOG.info(
        "Inserted records from RDS staging table: "
        + staging_table
        + " to RDS target table: "
        + target_table
    )
    _insert_table_load_stat_sql = INSERT_TABLE_LOAD_STAT_SQL.format(
        d_eng_monitor, d_eng_monitor_var, target_table, staging_table
    )
    LOG.info("Executing...  %s", _insert_table_load_stat_sql)
    RMP_RDS.execute(_insert_table_load_stat_sql)
    RMP_RDS.execute("commit;")
    LOG.info("Table load stats captured... " + str(d_eng_monitor))
    RMP_RDS.execute(TRUNCATE_SQL.format(staging_table))
    RMP_RDS.execute("commit;")
    LOG.info("Truncated RDS staging table: " + staging_table)
    LOG.info("Vacuuming table... " + target_table)
    RMP_RDS._vacuum(VACUUM_ANALYZE_SQL.format(target_table))
    LOG.info("Completed vacuum operations for... " + target_table)
    LOG.info("Completed updates with " + target_table)


table_to_sync = [
    {
        "dwh_table": "rategain.active_units_neighborhood",
        "ref_folder": "rategain_active_units_neighborhood",
        "extract_sql": "snowflake_sql/active_units_neighborhood.sql",
        "rds_target": "rategain.active_units_neighborhood",
    },
    {
        "dwh_table": "dashboards.units_derived",
        "ref_folder": "prod_repl_dashboards_units_derived",
        "extract_sql": "snowflake_sql/prod_repl_dashboards_units_derived.sql",
        "rds_target": "flatbook.units_derived",
    },
    {
        "dwh_table": "rm_platform.health_score_latest",
        "ref_folder": "rm_platform_health_score_latest",
        "extract_sql": "snowflake_sql/rm_platform_health_score_latest.sql",
        "rds_target": "rm_platform.health_score_latest",
    },
    {
        "dwh_table": "rm_platform.target_occ_rate",
        "ref_folder": "rm_platform_target_occ_rate",
        "extract_sql": "snowflake_sql/rm_platform_target_occ_rate.sql",
        "rds_target": "rm_platform.target_occ_rate",
    },
    {
        "dwh_table": "demand360.sources",
        "ref_folder": "demand360_sources",
        "extract_sql": "snowflake_sql/demand360_sources.sql",
        "rds_target": "demand360.sources",
    },
    {
        "dwh_table": "demand360.market_segment",
        "ref_folder": "demand360_market_segment",
        "extract_sql": "snowflake_sql/demand360_market_segment.sql",
        "rds_target": "demand360.market_segment",
    },
    {
        "dwh_table": "rm_platform.airdna_neighborhood",
        "ref_folder": "rm_platform_airdna_neighborhood",
        "extract_sql": "snowflake_sql/rm_platform_airdna_neighborhood.sql",
        "rds_target": "rm_platform.airdna_neighborhood",
    },
    {
        "dwh_table": "rm_platform.comp_price_ratio_automation",
        "ref_folder": "rm_platform_comp_price_ratio_automation",
        "extract_sql": "snowflake_sql/rm_platform_comp_price_ratio_automation.sql",
        "rds_target": "rm_platform.comp_price_ratio_automation",
    },
    {
        "dwh_table": "rm_platform.automation_blackout_dates",
        "ref_folder": "rm_platform_automation_blackout_dates",
        "extract_sql": "snowflake_sql/rm_platform_automation_blackout_dates.sql",
        "rds_target": "rm_platform.automation_blackout_dates",
    },
    {
        "dwh_table": "rm_platform.ltr_pricing_limits",
        "ref_folder": "rm_platform_ltr_pricing_limits",
        "extract_sql": "snowflake_sql/rm_platform_ltr_pricing_limits.sql",
        "rds_target": "rm_platform.ltr_pricing_limits",
    },
    {
        "dwh_table": "rm_platform.price_velocity_automation",
        "ref_folder": "rm_platform_price_velocity_automation",
        "extract_sql": "snowflake_sql/rm_platform_price_velocity_automation.sql",
        "rds_target": "rm_platform.price_velocity_automation",
    },
    {
        "dwh_table": "rm_platform.occupancy_multiplier",
        "ref_folder": "rm_platform_occupancy_multiplier",
        "extract_sql": "snowflake_sql/rm_platform_occupancy_multiplier.sql",
        "rds_target": "rm_platform.occupancy_multiplier",
    },
    {
        "dwh_table": "rm_platform.covid_booking_progress",
        "ref_folder": "rm_platform_covid_booking_progress",
        "extract_sql": "queries/covid_booking_progress.sql",
        "rds_target": "rm_platform.covid_booking_progress",
    },
    {
        "dwh_table": "rm_platform.availability_change_automation",
        "ref_folder": "rm_platform_availability_change_automation",
        "extract_sql": "snowflake_sql/rm_platform_availability_change_automation.sql",
        "rds_target": "rm_platform.availability_change_automation",
    },
    {
        "dwh_table": "rm_platform.rmp_item_list",
        "ref_folder": "rm_platform_rmp_item_list",
        "extract_sql": "snowflake_sql/rm_platform_rmp_item_list.sql",
        "rds_target": "rm_platform.rmp_item_list",
    },
    {
        "dwh_table": "rm_platform.price_guardrails",
        "ref_folder": "rm_platform_price_guardrails",
        "extract_sql": "snowflake_sql/rm_platform_price_guardrails.sql",
        "rds_target": "rm_platform.price_guardrails",
    },
    {
        "dwh_table": "rm_platform.bldg_br_booking_curve",
        "ref_folder": "rm_platform_building_bedroom_booking_curve",
        "extract_sql": "queries/bldg_br_booking_curve.sql",
        "rds_target": "rm_platform.bldg_br_booking_curve",
    },
    {
        "dwh_table": "flatbook.currency_exchange_rates",
        "ref_folder": "rm_platform_flatbook_currency_exchange_rates",
        "extract_sql": "snowflake_sql/flatbook_currency_rates.sql",
        "rds_target": "rm_platform.currency_exchange_rates",
    }
    # --- run only when new markets are launched - change sql  per requirement
    #    {
    #        'dwh_table': 'rm_platform.market_booking_progress',
    #        'ref_folder': 'rm_platform_market_booking_progress',
    #        'extract_sql': 'snowflake_sql/rm_platform_market_booking_progress.sql',
    #        'rds_target': 'rm_platform.market_booking_progress'
    #    }
]


def main():
    for entry in table_to_sync:
        source_schema_tbl = str(entry["dwh_table"])
        LOG.info(
            "Starting sync of Snowflake table __env: "
            + sf_db
            + "_ | "
            + source_schema_tbl
            + " to RDS RM-Platform, Date: "
            + execution_date
        )
        s3_folder_ref = execution_date + "/" + entry["ref_folder"]
        s3_path = S3_BUCKET + "/" + S3_FOLDER + "/" + s3_folder_ref
        namespace, table = source_schema_tbl.split(".")
        query_path = entry["extract_sql"]
        query_extract = jinja2.Template(_read_file(query_path)).render(
            dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
        )
        file_name = namespace + "_" + table + "_" + execution_date
        staging_tablespace = RMP_STAGING_SCHEMA + "." + table
        target_tablespace = entry["rds_target"]
        s3_file_key = s3_path + "/" + file_name

        LOG.info("Working on schema: " + namespace)
        LOG.info("Working on table: " + table)

        _unload_query_to_s3(query=query_extract, s3_key=s3_file_key)
        _load_s3_to_rds_postgres(
            s3_detail=s3_file_key,
            staging_table=staging_tablespace,
            target_table=target_tablespace,
            d_eng_monitor_var=source_schema_tbl,
        )
    index_query_path = "snowflake_sql/rebuild_tables_index.sql"
    index_query = _read_file(index_query_path)
    LOG.info("Starting indexing of tables...")
    RMP_RDS.execute(index_query)
    LOG.info("Completed table indexing...")
    LOG.info("All Done")


if __name__ == "__main__":
    main()
