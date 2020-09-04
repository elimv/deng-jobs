from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
import os
import jinja2

LOG = Util.get_logger(__name__)
aws_creds = AwsHook().get_credentials(region_name='us-east-1')
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='RM_PLATFORM',
                      schema='RM_PLATFORM')

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()

S3_BUCKET = str(os.getenv('S3_BUCKET'))
S3_FOLDER_LVL1 = "ym_datasets"
S3_FOLDER_LVL2 = "booking_curve_health_score"

d_eng_monitor = str(os.getenv('D_ENG_MONITOR'))
db_name = str(os.getenv('RMP_DB'))
schema_name = "RM_PLATFORM"
staging_schema_name = "RMP_STAGING"

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} AS SELECT * FROM {} WHERE 1=0"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} {} "
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {} "
DELETE_CURRENT_SQL = "DELETE FROM {} WHERE UPDATED_AT::date = CURRENT_DATE"
JOB_TRACKING = "INSERT INTO {} VALUES ('{}',{}, CURRENT_TIMESTAMP::timestamp_ntz, '{}')"
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM {}"
DROP_CLUSTER_SQL = "ALTER TABLE {} DROP CLUSTERING KEY"
ADD_CLUSTER_SQL = "ALTER TABLE {} CLUSTER BY ({}::date)"
DROP_TABLE_SQL = "DROP TABLE {}"
GRANT_SQL = "GRANT SELECT ON TABLE {} TO ROLE YIELD_MANAGEMENT"

RETENTION_CHECK_SQL = "SELECT COUNT(*) as RC_COUNT FROM {} WHERE UPDATED_AT::date <= DATEADD(YEAR,-2,CURRENT_DATE)"
RETENTION_SELECT_SQL = "SELECT * FROM {} WHERE UPDATED_AT::date <= DATEADD(YEAR,-2,CURRENT_DATE)"
RETENTION_DELETE_SQL = "DELETE FROM {} WHERE UPDATED_AT::date < DATEADD(YEAR,-2,CURRENT_DATE)"


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def _apply_d_engg_retention_policy_to_table(table):
    table_name = db_name + "." + schema_name + "." + table
    s3_path = S3_BUCKET + "/" + S3_FOLDER_LVL1 + "/" + S3_FOLDER_LVL2 + "/" + table + "/" + execution_date
    file_name = table_name + "_" + str(execution_timestamp) + "_"
    s3_file_key = s3_path + "/" + file_name
    retention_check_sql = RETENTION_CHECK_SQL.format(table_name)
    retention_record_count = DWH.ret_query(retention_check_sql)
    retention_record_check = retention_record_count[0]['RC_COUNT']
    LOG.info("Performing check... retention policy... ")
    if retention_record_check > 0:
        LOG.info("Archiving records in S3, before removal from table... ")
        retention_select_query = RETENTION_SELECT_SQL.format(table_name)
        _archive_results_to_s3(query=retention_select_query,
                               s3_key=s3_file_key)
        retention_delete_sql = RETENTION_DELETE_SQL.format(table_name)
        LOG.info("Deleting records... %s", retention_delete_sql)
        DWH.execute(retention_delete_sql)
        LOG.info("Done... Retention Policy applied on... " + table_name)
        activity_type = 'RECORDS_DELETE - RETENTION_POLICY | ' + str(execution_timestamp)
        DWH.execute(JOB_TRACKING.format(d_eng_monitor, table_name, retention_record_check, activity_type))
        LOG.info("Table updates noted ... " + d_eng_monitor)
    else:
        LOG.info("No records for s3 archival... ")


def _log_data_engg_monitoring_table_snowflake(staging_table, final_table):
    rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    activity_type = '0.0.0 2020-07-10 v1 Release | TABLE_INSERT : ' + str(execution_timestamp)
    DWH.execute(JOB_TRACKING.format(d_eng_monitor, final_table, rec_count[0]['RC_COUNT'], activity_type))
    DWH.execute(GRANT_SQL.format(d_eng_monitor))
    LOG.info("Table updates noted... " + d_eng_monitor)
    table_nm = final_table.split(".")[-1]
    _apply_d_engg_retention_policy_to_table(table=table_nm)


def _archive_results_to_s3(query,
                           s3_key,
                           aws_key_id=aws_creds[0],
                           aws_secret_key=aws_creds[1],
                           aws_session_token=aws_creds[2]):
    unload_query = '''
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
    '''.format(s3_key=s3_key,
               query=query,
               aws_key_id=aws_key_id,
               aws_secret_key=aws_secret_key,
               aws_session_token=aws_session_token)
    LOG.info("Executing Snowflake query unload to s3...")
    # LOG.info(unload_query)
    DWH.execute(unload_query)
    LOG.info("Unload to S3 complete: s3://" + s3_key)


def _add_cluster_to_table(table_name, cluster_columns):
    clustered_table = db_name + "." + schema_name + "." + table_name
    add_cluster_to_table_sql = ADD_CLUSTER_SQL.format(clustered_table, cluster_columns)
    LOG.info("Adding clusters for... " + clustered_table)
    DWH.execute(DROP_CLUSTER_SQL.format(clustered_table))
    LOG.info("Executing... %s", add_cluster_to_table_sql)
    DWH.execute(add_cluster_to_table_sql)
    LOG.info("Done... Clustering operations completed for..." + clustered_table)


def _snowflake_insert_table_from_transform_query(table):
    staging_table = db_name + "." + staging_schema_name + "." + table
    final_table = db_name + "." + schema_name + "." + table
    dir_path = os.path.dirname(os.path.realpath(__file__))
    transform_sql_dir_path = "queries/" + table.lower() + ".sql"
    transform_sql_template = _read_file(dir_path, transform_sql_dir_path)
    transform_sql = jinja2.Template(transform_sql_template).render(rmp_db=db_name)
    LOG.info("Working on... " + final_table)
    # DWH.execute(DROP_TABLE_SQL.format(final_table))
    # DWH.execute(CREATE_TABLE_SQL.format(staging_table, final_table))

    truncate_table_sql = TRUNCATE_TABLE_SQL.format(staging_table)
    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")

    insert_sql_to_staging_sql = INSERT_QUERY_SQL.format(staging_table, transform_sql)
    LOG.info("Executing... INSERT INTO staging-table")
    # LOG.info("%s", insert_sql_to_staging_sql)
    DWH.execute(insert_sql_to_staging_sql)
    LOG.info("Inserted records... into staging table... " + staging_table)

    delete_current_date_sql = DELETE_CURRENT_SQL.format(final_table)
    LOG.info("Deleting... UPDATED_AT = CURRENT_DATE records, if any from " + final_table + "... %s",
             delete_current_date_sql)
    DWH.execute(delete_current_date_sql)
    LOG.info("Deleted records loaded today i.e. CURRENT_DATE from... " + final_table)

    insert_table_staging_to_final_sql = INSERT_TABLE_SQL.format(final_table, staging_table)
    LOG.info("Executing... %s", insert_table_staging_to_final_sql)
    DWH.execute(insert_table_staging_to_final_sql)
    LOG.info("Final table... " + final_table + " updated... " + str(execution_timestamp))
    _log_data_engg_monitoring_table_snowflake(staging_table=staging_table,
                                              final_table=final_table)
    DWH.execute(truncate_table_sql)
    LOG.info("updates completed for... " + final_table + " date : " + str(execution_date))


table_names = [
    {
        'primary_table': 'hsbdc_staging',
        'clustering_key': 'updated_at'
    },
    {
        'primary_table': 'health_scores_covid',
        'clustering_key': 'updated_at'
    }
]


def main():
    LOG.info("Starting...  Booking Curve Health Scores... " + str(execution_timestamp))
    for table in table_names:
        table_nm = table['primary_table'].upper()
        columns_in_cluster = table['clustering_key'].upper()
        s3_file_key = S3_BUCKET + "/" + S3_FOLDER_LVL1 + "/" + S3_FOLDER_LVL2 + "/" + table_nm.lower() + "/" + str(
            execution_date) + "/" + table_nm.lower() + "_" + str(execution_timestamp) + "_"
        dir_path = os.path.dirname(os.path.realpath(__file__))
        transform_query_path = "queries/" + table_nm.lower() + ".sql"
        transform_read_file_ = _read_file(dir_path, transform_query_path)
        transform_query = jinja2.Template(transform_read_file_).render(rmp_db=db_name)
        _snowflake_insert_table_from_transform_query(table=table_nm)
        _add_cluster_to_table(table_name=table_nm,
                              cluster_columns=columns_in_cluster)
        _archive_results_to_s3(query=transform_query,
                               s3_key=s3_file_key)
        LOG.info("Proceed... next table...")

    LOG.info("All Done ;-)")


if __name__ == '__main__':
    main()
