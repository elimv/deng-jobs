import os
from sonder_snowflake import SonderSnowflake
from util import Util

LOG = Util.get_logger(__name__)

rmp_database = os.getenv('RMP_DATABASE')
staging_database = os.getenv('STAGING_DB')

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

RMP = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=rmp_database,
                      schema='rm_platform')

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} LIKE {} "
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} ({})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {} "
DELETE_RECORDS_SQL = "DELETE FROM {} WHERE SNAPSHOT_DATE = CURRENT_DATE"


table = [
    {
        'staging_db': staging_database, #'dwh_dev',
        'staging_schema': 'rmp_staging',
        'sql_query': 'queries/collection_prices.sql',
        'target_db': rmp_database,
        'target_schema': 'rm_platform',
        'table': 'collection_prices'
    }
]

for entry in table:
    staging_db = entry['staging_db']
    staging_schema = entry['staging_schema']
    staging_table = staging_db + "." + staging_schema + "." + entry['table']
    target_db = entry['target_db']
    target_schema = entry['target_schema']
    target_table = target_db + "." + target_schema + "." + entry['table']
    dir_path = os.path.dirname(os.path.realpath(__file__))
    query_path = entry['sql_query']
    sql_query = _read_file(dir_path, query_path)
    LOG.info("Creating staging table as: " + CREATE_TABLE_SQL.format(staging_table, target_table))
    RMP.execute(CREATE_TABLE_SQL.format(staging_table, target_table))
    LOG.info("Insert to staging table as: " + INSERT_QUERY_SQL.format(staging_table, sql_query))
    RMP.execute(INSERT_QUERY_SQL.format(staging_table, sql_query))
    LOG.info("Delete current_date records as: " + DELETE_RECORDS_SQL.format(target_table))
    RMP.execute(DELETE_RECORDS_SQL.format(target_table))
    LOG.info("Insert records from staging to final as: " + INSERT_TABLE_SQL.format(target_table, staging_table))
    RMP.execute(INSERT_TABLE_SQL.format(target_table, staging_table))
    LOG.info("Truncate staging table as: " + TRUNCATE_TABLE_SQL.format(staging_table))
    RMP.execute(TRUNCATE_TABLE_SQL.format(staging_table))
LOG.info("All Done")
