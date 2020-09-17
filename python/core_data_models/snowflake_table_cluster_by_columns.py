from dengbase.sonder_snowflake import SonderSnowflake
from datetime import datetime
from dengbase.util import Util
import os

LOG = Util.get_logger(__name__)
execution_timestamp = datetime.now()
prod_repl_db = str(os.getenv('PROD_REPL_DB')).upper()
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='DATA_ETL',
                      account='yq44389.us-east-1',
                      role='PROD_WRITEREAD',
                      database=prod_repl_db,
                      schema='CORE_DATA_MODELS')

DROP_CLUSTER_SQL = "ALTER TABLE {} DROP CLUSTERING KEY"
ADD_CLUSTER_SQL = "ALTER TABLE {} CLUSTER BY ({})"


def _add_cluster_to_table (table, columns):
    LOG.info("Adding clusters for... " + table)
    DWH.execute(DROP_CLUSTER_SQL.format(table))
    LOG.info("Executing..." + ADD_CLUSTER_SQL.format(table, columns))
    DWH.execute(ADD_CLUSTER_SQL.format(table, columns))
    LOG.info("Done... Clustering operations completed for..." + table)


tables_to_cluster = [
    {
        'database': prod_repl_db,
        'schema': "CORE_DATA_MODELS",
        'table': "DIM_UNIT",
        'columns': "CITY_ID, ID, BUILDING_REF"
    },
    {
        'database': prod_repl_db,
        'schema': "CORE_DATA_MODELS",
        'table': "FACT_INQUIRY",
        'columns': "UNIT_ID, INQUIRY_ID, TABLE_SOURCE"
    },
    {
        'database': prod_repl_db,
        'schema': "CORE_DATA_MODELS",
        'table': "AGG_UNIT_ECONOMICS_DAILY",
        'columns': "UNIT_ID, DATE"
    },
    {
        'database': prod_repl_db,
        'schema': "CDM_SNAPSHOTS",
        'table': "AGG_UNIT_ECONOMICS_DAILY_SNAPSHOTS",
        'columns': "UNIT_ID, DATE, SNAPSHOT_DATE"
    },
]


def main():

    for table in tables_to_cluster:
        db = table['database']
        schema = table['schema']
        tbl_nm = table['table']
        cluster_by_cols = table['columns']
        table_nm = db + "." + schema + "." + tbl_nm
        LOG.info("Starting... clustering operations for... " + table_nm.upper() + str(execution_timestamp))
        _add_cluster_to_table(table=table_nm, columns=cluster_by_cols)
    LOG.info("All Done ;-) ")


if __name__ == '__main__':
    main()
