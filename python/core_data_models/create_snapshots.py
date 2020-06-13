from sonder_snowflake import SonderSnowflake
from util import Util
from datetime import datetime
import os

LOG = Util.get_logger(__name__)

#TO-DO 1: Add clustering keys
#TO-DO 2: Table Retention and Archival

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='PROD_WRITEREAD',
                      database='prod_repl',
                      schema='core_data_models')

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} AS SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} "
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} (SELECT * FROM {})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT *, CURRENT_DATE as SNAPSHOT_DATE FROM {} "
DELETE_RECORDS_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = CURRENT_DATE"
JOB_TRACKING = "INSERT INTO DWH.DATA_JOB_MONITORING.CORE_DATA_MODELS VALUES ('{}',{}, CURRENT_TIMESTAMP::timestamp_ntz)"
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM {}"

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
db_name = "PROD_REPL"
schema_name = "CORE_DATA_MODELS"
staging_db_name = "PROD_REPL_DEV"


def _table_operations (table):
    primary_table_name = table
    snapshot_table_name = primary_table_name + '_SNAPSHOTS'
    primary_table = db_name + "." + schema_name + "." + primary_table_name
    staging_table = staging_db_name + "." + schema_name + "." + snapshot_table_name
    final_table = db_name + "." + schema_name + "." + snapshot_table_name
    LOG.info("Working on " + final_table)

    #DWH.execute(CREATE_TABLE_SQL.format(staging_table, primary_table))
    #DWH.execute(CREATE_TABLE_SQL.format(final_table, primary_table))

    LOG.info("Executing... " + TRUNCATE_TABLE_SQL.format(staging_table))
    DWH.execute(TRUNCATE_TABLE_SQL.format(staging_table))
    LOG.info("Truncated... staging table")

    LOG.info("Executing... " + INSERT_TABLE_SQL.format(staging_table, primary_table))
    DWH.execute(INSERT_TABLE_SQL.format(staging_table, primary_table))
    LOG.info("Inserted records... into staging table... " + staging_table + " from " + primary_table)

    LOG.info("Deleting... CURRENT_DATE snapshot from " + final_table + "... " + DELETE_RECORDS_SQL.format(final_table))
    DWH.execute(DELETE_RECORDS_SQL.format(final_table))
    LOG.info("Deleted CURRENT_DATE snapshot from " + final_table)

    LOG.info("Executing... " + INSERT_QUERY_SQL.format(final_table, staging_table))
    DWH.execute(INSERT_QUERY_SQL.format(final_table, staging_table))
    LOG.info("Final table " + final_table + " updated... " + str(execution_timestamp))

    rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    DWH.execute(JOB_TRACKING.format(final_table, rec_count[0]['RC_COUNT']))
    LOG.info("Table update noted...")

    LOG.info("Executing... " + TRUNCATE_TABLE_SQL.format(staging_table))
    DWH.execute(TRUNCATE_TABLE_SQL.format(staging_table))
    LOG.info("Truncated... staging table")



table_names = [
    {'primary_table': 'DIM_CITY'},
    {'primary_table': 'DIM_UNIT'},
    {'primary_table': 'DIM_UNIT_CALENDAR_DAILY'},
    {'primary_table': 'FACT_INQUIRY'},
    {'primary_table': 'FACT_INQUIRY_ADJUSTMENT'},
    {'primary_table': 'FACT_REVENUE'},
    {'primary_table': 'FACT_REVENUE_DAILY'},
    {'primary_table': 'FACT_UNIT_ECONOMIC_TRANSACTIONS'},
    {'primary_table': 'AGG_UNIT_ECONOMICS_DAILY'},
    {'primary_table': 'AGG_UNIT_ECONOMICS_MONTHLY'}
]

LOG.info("Starting... CORE_DATA_MODELS snapshot table creation... " + str(execution_timestamp))
for table in table_names:
    table_nm = table['primary_table']
    _table_operations(table=table_nm)

