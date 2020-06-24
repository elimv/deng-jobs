from sonder_snowflake import SonderSnowflake
from util import Util
from datetime import datetime
from aws_hook import AwsHook
import os

LOG = Util.get_logger(__name__)
aws_creds = AwsHook().get_credentials(region_name='us-east-1')
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='PROD_WRITEREAD',
                      database='prod_repl',
                      schema='core_data_models')

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} AS SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} WHERE 1=0"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} (SELECT * FROM {})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} "
DELETE_CURRENT_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = CURRENT_DATE"
JOB_TRACKING = "INSERT INTO DWH.DATA_JOB_MONITORING.CORE_DATA_MODELS VALUES ('{}',{}, CURRENT_TIMESTAMP::timestamp_ntz, '{}')"
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM {}"
DROP_CLUSTER_SQL = "ALTER TABLE {} DROP CLUSTERING KEY"
ADD_CLUSTER_SQL = "ALTER TABLE {} CLUSTER BY ({})"
DROP_TABLE_SQL = "DROP TABLE {}"
DELETE_RETENTION_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE < DATEADD(YEAR,-2,CURRENT_DATE)"

#TO-DO 2: Table Retention and Archival
#TO-DO 3: Identify additional clustering keys for each table

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
db_name = "DWH"
schema_name = "CORE_DATA_MODELS"
staging_db_name = "DWH_DEV"

S3_BUCKET = "sonder-datalake-prod"
S3_FOLDER_LVL1 = "core_data_models"
S3_FOLDER_LVL2 = "snapshot_archival"

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

def _table_update_operations (table):
    primary_table_name = table
    snapshot_table_name = primary_table_name + '_SNAPSHOTS'
    primary_table = db_name + "." + schema_name + "." + primary_table_name
    staging_table = staging_db_name + "." + schema_name + "." + snapshot_table_name
    final_table = db_name + "." + schema_name + "." + snapshot_table_name
    LOG.info("Working on " + final_table)

    #DWH.execute(DROP_TABLE_SQL.format(final_table))
    #DWH.execute(CREATE_TABLE_SQL.format(staging_table, primary_table))
    #DWH.execute(CREATE_TABLE_SQL.format(final_table, primary_table))

    LOG.info("Executing... " + TRUNCATE_TABLE_SQL.format(staging_table))
    DWH.execute(TRUNCATE_TABLE_SQL.format(staging_table))
    LOG.info("Truncated... staging table")

    LOG.info("Executing... " + INSERT_TABLE_SQL.format(staging_table, primary_table))
    DWH.execute(INSERT_TABLE_SQL.format(staging_table, primary_table))
    LOG.info("Inserted records... into staging table... " + staging_table + " from " + primary_table)

    LOG.info("Deleting... CURRENT_DATE snapshot from " + final_table + "... " + DELETE_CURRENT_SQL.format(final_table))
    DWH.execute(DELETE_CURRENT_SQL.format(final_table))
    LOG.info("Deleted CURRENT_DATE snapshot from " + final_table)

    LOG.info("Executing... " + INSERT_QUERY_SQL.format(final_table, staging_table))
    DWH.execute(INSERT_QUERY_SQL.format(final_table, staging_table))
    LOG.info("Final table " + final_table + " updated... " + str(execution_timestamp))

    rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    activity_type = 'TABLE_INSERT'
    DWH.execute(JOB_TRACKING.format(final_table, rec_count[0]['RC_COUNT'], activity_type))
    LOG.info("Table update noted...")

    LOG.info("Executing... " + TRUNCATE_TABLE_SQL.format(staging_table))
    DWH.execute(TRUNCATE_TABLE_SQL.format(staging_table))
    LOG.info("Truncated... staging table")

def _add_cluster_to_table (table, column):
    table_name = table
    cluster_columns = column
    clustered_table = db_name + "." + schema_name + "." + table_name + '_SNAPSHOTS'
    LOG.info("Adding clusters for... " + clustered_table)
    DWH.execute(DROP_CLUSTER_SQL.format(clustered_table))
    LOG.info("Executing..." + ADD_CLUSTER_SQL.format(clustered_table, cluster_columns))
    DWH.execute(ADD_CLUSTER_SQL.format(clustered_table, cluster_columns))
    LOG.info("Done clustering ops..")

def _unload_query_to_s3(query,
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
    LOG.info(unload_query)
    DWH.execute(unload_query)
    LOG.info("Unload to S3 complete: s3://" + s3_key)

def _apply_retention_records (table):
    pass

table_names = [
    {
        'primary_table': 'DIM_CITY',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'DIM_UNIT',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'DIM_UNIT_CALENDAR_DAILY',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'FACT_INQUIRY',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'FACT_INQUIRY_ADJUSTMENT',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'FACT_REVENUE',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'FACT_REVENUE_DAILY',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'FACT_UNIT_ECONOMIC_TRANSACTIONS',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'AGG_UNIT_ECONOMICS_DAILY',
        'clustering_key': 'SNAPSHOT_DATE'
    },
    {
        'primary_table': 'AGG_UNIT_ECONOMICS_MONTHLY',
        'clustering_key': 'SNAPSHOT_DATE'
    }
]

def main():
    LOG.info("Starting... CORE_DATA_MODELS snapshot table creation... " + str(execution_timestamp))
    for table in table_names:
        table_nm = table['primary_table']
        columns_in_cluster = table['clustering_key']
        _table_update_operations(table=table_nm)
        _add_cluster_to_table(table=table_nm,
                              column=columns_in_cluster)

    LOG.info("All Done ;-)")

if __name__=='__main__':
    main()