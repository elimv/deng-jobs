import jinja2
import os
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

LOG = Util.get_logger(__name__)
aws_creds = AwsHook().get_credentials(region_name="us-east-1")
DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="prod_repl",
    schema="core_data_models",
)

CREATE_TABLE_SQL = (
    "CREATE TABLE IF NOT EXISTS {} AS SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} WHERE 1=0"
)
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} (SELECT * FROM {})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} "
DELETE_CURRENT_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = CURRENT_DATE"
JOB_TRACKING = (
    "INSERT INTO {}.DATA_JOB_MONITORING.{} VALUES ('{}',{}, CURRENT_TIMESTAMP::timestamp_ntz, '{}')"
)
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM {}"
DROP_CLUSTER_SQL = "ALTER TABLE {} DROP CLUSTERING KEY"
ADD_CLUSTER_SQL = "ALTER TABLE {} CLUSTER BY ({})"
DROP_TABLE_SQL = "DROP TABLE {}"
RETENTION_CHECK_SQL = (
    "SELECT COUNT(*) as RC_COUNT FROM {} WHERE SNAPSHOT_DATE <= DATEADD(YEAR,-2,CURRENT_DATE)"
)
RETENTION_SELECT_SQL = "SELECT * FROM {} WHERE SNAPSHOT_DATE <= DATEADD(YEAR,-2,CURRENT_DATE)"
RETENTION_DELETE_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE < DATEADD(YEAR,-2,CURRENT_DATE)"
GRANT_SQL_RO_GENERAL = "GRANT SELECT ON ALL TABLES IN SCHEMA {}.{} TO ROLE READONLY_GENERAL"
INSERT_INTO_SQL = "INSERT INTO {}.DATA_JOB_MONITORING.{} {}"

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
dwh_db = str(os.getenv("DWH_DB"))
db_name = str(os.getenv("PROD_REPL_DB"))
schema_name = "CDM_SNAPSHOTS"
staging_schema_name = "CDM_SNAPSHOTS_STAGING"
S3_BUCKET = str(os.getenv("S3_BUCKET"))
S3_FOLDER_LVL1 = "core_data_models"
S3_FOLDER_LVL2 = "snapshot_archival"
snapshots_table_nm = "CDM_SNAPSHOTS"
cdm_table_nm = "CORE_DATA_MODELS"


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def _grant_role_on_schema():
    LOG.info("Grant roles... ")
    DWH.execute(GRANT_SQL_RO_GENERAL.format(db_name, schema_name))
    LOG.info("Completed role grant... " + db_name + "." + schema_name)


def _table_update_operations(table):
    primary_table_name = table
    snapshot_table_name = primary_table_name + "_SNAPSHOTS"
    primary_table = db_name + "." + "CORE_DATA_MODELS" + "." + primary_table_name
    staging_table = db_name + "." + staging_schema_name + "." + snapshot_table_name
    final_table = db_name + "." + schema_name + "." + snapshot_table_name
    LOG.info("Working on " + final_table)

    # DWH.execute(DROP_TABLE_SQL.format(final_table))
    create_table_staging_sql = CREATE_TABLE_SQL.format(staging_table, primary_table)
    LOG.info("Executing... %s", create_table_staging_sql)
    DWH.execute(create_table_staging_sql)
    LOG.info("Created.. staging table")

    truncate_table_sql = TRUNCATE_TABLE_SQL.format(staging_table)
    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")

    insert_table_primary_to_staging_sql = INSERT_TABLE_SQL.format(staging_table, primary_table)
    LOG.info("Executing... %s", insert_table_primary_to_staging_sql)
    DWH.execute(insert_table_primary_to_staging_sql)
    LOG.info(
        "Inserted records... into staging table... " + staging_table + " from " + primary_table
    )

    create_table_final_sql = CREATE_TABLE_SQL.format(final_table, primary_table)
    LOG.info("Executing... %s", create_table_final_sql)
    DWH.execute(create_table_final_sql)
    LOG.info("Created... final table")

    delete_current_date_sql = DELETE_CURRENT_SQL.format(final_table)
    LOG.info(
        "Deleting... CURRENT_DATE snapshot from " + final_table + "... %s", delete_current_date_sql
    )
    DWH.execute(delete_current_date_sql)
    LOG.info("Deleted CURRENT_DATE snapshot from " + final_table)

    insert_table_staging_to_final_sql = INSERT_QUERY_SQL.format(final_table, staging_table)
    LOG.info("Executing... %s", insert_table_staging_to_final_sql)
    DWH.execute(insert_table_staging_to_final_sql)
    LOG.info("Final table " + final_table + " updated... " + str(execution_timestamp))

    rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    activity_type = "TABLE_INSERT"
    DWH.execute(
        JOB_TRACKING.format(
            dwh_db, snapshots_table_nm, final_table, rec_count[0]["RC_COUNT"], activity_type
        )
    )
    LOG.info(
        "Table updates noted...  " + str(dwh_db) + ".DATA_JOB_MONITORING." + str(snapshots_table_nm)
    )

    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")


def _add_cluster_to_table(table, column):
    table_name = table
    cluster_columns = column
    clustered_table = db_name + "." + schema_name + "." + table_name + "_SNAPSHOTS"
    LOG.info("Adding clusters for... " + clustered_table)
    DWH.execute(DROP_CLUSTER_SQL.format(clustered_table))
    LOG.info("Executing..." + ADD_CLUSTER_SQL.format(clustered_table, cluster_columns))
    DWH.execute(ADD_CLUSTER_SQL.format(clustered_table, cluster_columns))
    LOG.info("Done... Clustering operations completed for..." + clustered_table)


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
    LOG.info(unload_query)
    DWH.execute(unload_query)
    LOG.info("Unload to S3 complete: s3://" + s3_key)


# def _apply_retention_records(table):
#     table_name = db_name + "." + schema_name + "." + table + "_SNAPSHOTS"
#     s3_path = (
#         S3_BUCKET
#         + "/"
#         + S3_FOLDER_LVL1
#         + "/"
#         + S3_FOLDER_LVL2
#         + "/"
#         + table
#         + "_SNAPSHOTS"
#         + "/"
#         + execution_date
#     )
#     file_name = table_name + "_" + str(execution_timestamp) + "_"
#     s3_file_key = s3_path + "/" + file_name
#     retention_check_sql = RETENTION_CHECK_SQL.format(table_name)
#     retention_record_count = DWH.ret_query(retention_check_sql)
#     retention_record_check = retention_record_count[0]["RC_COUNT"]
#     LOG.info("Performing check... retention policy... ")
#     if retention_record_check > 0:
#         LOG.info("Archiving records in S3, before removal from table... ")
#         retention_select_query = RETENTION_SELECT_SQL.format(table_name)
#         _unload_query_to_s3(query=retention_select_query, s3_key=s3_file_key)

#         retention_delete_sql = RETENTION_DELETE_SQL.format(table_name)
#         LOG.info("Deleting records... %s", retention_delete_sql)
#         DWH.execute(retention_delete_sql)
#         LOG.info("Done... Retention Policy applied on... " + table_name)
#         activity_type = "RECORDS_DELETE - RETENTION_POLICY"
#         DWH.execute(
#             JOB_TRACKING.format(
#                 dwh_db, snapshots_table_nm, table_name, retention_record_check, activity_type
#             )
#         )
#         LOG.info(
#             "Table updates noted ...  "
#             + str(dwh_db)
#             + ".DATA_JOB_MONITORING."
#             + str(snapshots_table_nm)
#         )
#     else:
#         LOG.info("No records to archive... ")


def _log_cdm_table_stats():
    dir_path = os.path.dirname(os.path.realpath(__file__))
    sql_file_path = "queries/" + "snowflake_table_stats.sql"
    sql_template = _read_file(dir_path, sql_file_path)
    sql_to_execute = jinja2.Template(sql_template).render(
        prod_repl_db=db_name.upper(), cdm_table_nm=cdm_table_nm
    )
    cdm_job_track_sql = INSERT_INTO_SQL.format(dwh_db.upper(), cdm_table_nm, sql_to_execute)
    LOG.info("Executing... " + db_name.upper() + "." + cdm_table_nm + " ...table counts")
    DWH.execute(cdm_job_track_sql)
    LOG.info("Table counts recorded... " + dwh_db.upper() + ".DATA_JOB_MONITORING." + cdm_table_nm)


table_names = [
    {"primary_table": "DIM_CITY", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "DIM_CURRENCY", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "DIM_CURRENCY_PLANNING", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "DIM_UNIT", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "DIM_UNIT_CALENDAR_DAILY", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "FACT_INQUIRY", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "FACT_INQUIRY_ADJUSTMENT", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "FACT_REVENUE", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "FACT_REVENUE_DAILY", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "FACT_UNIT_ECONOMIC_TRANSACTIONS", "clustering_key": "SNAPSHOT_DATE"},
    {"primary_table": "AGG_UNIT_ECONOMICS_DAILY", "clustering_key": "UNIT_ID, DATE, SNAPSHOT_DATE"},
    {
        "primary_table": "AGG_UNIT_ECONOMICS_MONTHLY",
        "clustering_key": "SNAPSHOT_DATE,MONTH_DATE,UNIT_ID",
    },
    {"primary_table": "AGG_UNIT_BOOKING_ACTIVITY", "clustering_key": "DATE,SNAPSHOT_DATE,UNIT_ID"},
    {"primary_table": "AGG_CITY_BOOKING_ACTIVITY", "clustering_key": "DATE,SNAPSHOT_DATE,CITY_ID"},
    {
        "primary_table": "AGG_INQUIRY_BOOKING_ACTIVITY",
        "clustering_key": "DATE,SNAPSHOT_DATE,INQUIRY_ID",
    },
    {
        "primary_table": "AGG_RENTAL_SITE_BOOKING_ACTIVITY",
        "clustering_key": "DATE,SNAPSHOT_DATE,RENTAL_SITE_ID",
    },
    {"primary_table": "FACT_REVENUE_BOOKING_ACTIVITY", "clustering_key": "DATE,SNAPSHOT_DATE"},
    {"primary_table": "FACT_BOOKING_ACTIVITY", "clustering_key": "SNAPSHOT_DATE"},
    {
        "primary_table": "AGG_CITY_ECONOMICS_MONTHLY",
        "clustering_key": "SNAPSHOT_DATE,MONTH_DATE,CITY_ID",
    },
    {
        "primary_table": "FACT_PRICE_AVAILABILITY",
        "clustering_key": "TARGET_DATE,SNAPSHOT_DATE,UNIT_ID",
    },
    {"primary_table": "FACT_PAYMENT", "clustering_key": "SNAPSHOT_DATE,INQUIRY_ID"},
    {"primary_table": "FACT_ONBOARDING_SPACE", "clustering_key": "SNAPSHOT_DATE,ONBOARDING_ID"},
    {"primary_table": "DIM_ONBOARDING", "clustering_key": "SNAPSHOT_DATE,ONBOARDING_ID"},
]


def main():
    _log_cdm_table_stats()
    LOG.info(
        f"Starting... CORE_DATA_MODELS snapshot table creation... env : {db_name} | {dwh_db} | {execution_timestamp}"
    )
    for table in table_names:
        table_nm = table["primary_table"]
        columns_in_cluster = table["clustering_key"]
        _table_update_operations(table=table_nm)
        _add_cluster_to_table(table=table_nm, column=columns_in_cluster)
        # _apply_retention_records(table=table_nm)
    _grant_role_on_schema()
    LOG.info("All Done ;-)")


if __name__ == "__main__":
    main()
