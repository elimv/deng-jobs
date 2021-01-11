from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
import os
import jinja2

LOG = Util.get_logger(__name__)
d_eng_monitor = str(os.getenv('D_ENG_MONITOR'))
prod_repl_db = str(os.getenv('PROD_REPL_DB'))
rmp_db = str(os.getenv('RMP_DB'))
S3_BUCKET = str(os.getenv('S3_BUCKET'))
S3_FOLDER_LVL1 = "cdm_dashboards"
#S3_FOLDER_LVL2 = "otb_dashboard"
schema_name = "DASHBOARDS"
staging_schema_name = schema_name + "_STAGING"
aws_creds = AwsHook().get_credentials(region_name='us-east-1')
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DATA',
                      database=prod_repl_db,
                      schema=schema_name)

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()

CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} AS SELECT * FROM {} WHERE 1=0"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} {} "
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {} "
DELETE_CURRENT_SQL = "DELETE FROM {} WHERE DW_UPDATE_AT::date = CURRENT_DATE"
JOB_TRACKING = "INSERT INTO {} VALUES ('{}',{}, CURRENT_TIMESTAMP::timestamp_ntz, '{}')"
COUNT_RECORDS_SQL = "SELECT COUNT(*) as RC_COUNT FROM {}"
DROP_CLUSTER_SQL = "ALTER TABLE {} DROP CLUSTERING KEY"
ADD_CLUSTER_SQL = "ALTER TABLE {} CLUSTER BY ({}::date)"
DROP_TABLE_SQL = "DROP TABLE {}"
GRANT_SQL = "GRANT SELECT ON TABLE {} TO ROLE READONLY_GENERAL"

RETENTION_CHECK_SQL = "SELECT COUNT(*) as RC_COUNT FROM {} WHERE DW_UPDATE_AT::date <= DATEADD(YEAR,-2,CURRENT_DATE)"
RETENTION_SELECT_SQL = "SELECT * FROM {} WHERE DW_UPDATE_AT::date <= DATEADD(YEAR,-2,CURRENT_DATE)"
RETENTION_DELETE_SQL = "DELETE FROM {} WHERE DW_UPDATE_AT::date < DATEADD(YEAR,-2,CURRENT_DATE)"


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def _log_data_engg_monitoring_table_snowflake(staging_table, final_table):
    rec_count = DWH.ret_query(COUNT_RECORDS_SQL.format(staging_table))
    activity_type = 'TABLE INSERT AT : ' + str(execution_timestamp)
    DWH.execute(JOB_TRACKING.format(d_eng_monitor, final_table, rec_count[0]['RC_COUNT'], activity_type))
    DWH.execute(GRANT_SQL.format(d_eng_monitor))
    LOG.info("Table updates noted... " + d_eng_monitor)


def _add_cluster_to_table(table_name, cluster_columns):
    clustered_table = prod_repl_db + "." + schema_name + "." + table_name
    add_cluster_to_table_sql = ADD_CLUSTER_SQL.format(clustered_table, cluster_columns)
    LOG.info("Adding clusters for... " + clustered_table)
    DWH.execute(DROP_CLUSTER_SQL.format(clustered_table))
    LOG.info("Executing... %s", add_cluster_to_table_sql)
    DWH.execute(add_cluster_to_table_sql)
    LOG.info("Done... Clustering operations completed for..." + clustered_table)


def _snowflake_insert_table_from_transform_query(table):
    staging_table = prod_repl_db + "." + staging_schema_name + "." + table
    final_table = prod_repl_db + "." + schema_name + "." + table
    dir_path = os.path.dirname(os.path.realpath(__file__))
    transform_sql_dir_path = "queries/" + table.lower() + ".sql"
    transform_sql_template = _read_file(dir_path, transform_sql_dir_path)
    transform_sql = jinja2.Template(transform_sql_template).render(prod_repl_db=prod_repl_db, rmp_db=rmp_db)
    LOG.info("Working on... " + final_table)
    # DWH.execute(DROP_TABLE_SQL.format(final_table))
    # DWH.execute(CREATE_TABLE_SQL.format(staging_table, final_table))

    truncate_table_sql = TRUNCATE_TABLE_SQL.format(staging_table)
    LOG.info("Executing... %s", truncate_table_sql)
    DWH.execute(truncate_table_sql)
    LOG.info("Truncated... staging table")

    insert_sql_to_staging_sql = INSERT_QUERY_SQL.format(staging_table, transform_sql)
    LOG.info("Executing... INSERT INTO staging-table")
    #LOG.info("%s", insert_sql_to_staging_sql)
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
        'primary_table': 'otb_dashboard_v2',
        'clustering_key': 'stay_date, unit_id, snapshot_date'
    }
]


def main():
    LOG.info("Starting...  CDM Dashboard datasets... " + " |Date : " + str(execution_date) + " |Env: " + prod_repl_db + "; " + rmp_db + "; " + d_eng_monitor)
    for table in table_names:
        table_nm = table['primary_table'].upper()
        columns_in_cluster = table['clustering_key'].upper()
        LOG.info("dashboard : " + table_nm + " ...|Date : " + str(execution_timestamp))
        _snowflake_insert_table_from_transform_query(table=table_nm)
        _add_cluster_to_table(table_name=table_nm,
                              cluster_columns=columns_in_cluster)
        LOG.info("Proceed... next dashboard dataset...")
    LOG.info("All Done ;-)")


if __name__ == '__main__':
    main()