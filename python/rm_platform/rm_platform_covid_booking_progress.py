from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
import os
import jinja2


LOG = Util.get_logger(__name__)
aws_creds = AwsHook().get_credentials(region_name='us-east-1')
execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
db_name = str(os.getenv('RMP_DB')).upper()
PROD_REPL_DB = str(os.getenv('PROD_REPL_DB'))
S3_BUCKET = str(os.getenv('S3_BUCKET'))
S3_FOLDER_LVL1 = "covid_booking_progress"
S3_FOLDER_LVL2 = "snowflake_{}_{}_{}"
schema_name = "RM_PLATFORM"
staging_schema_name = "RMP_STAGING"
CREATE_TABLE_SQL = "CREATE OR REPLACE TABLE {} AS SELECT * FROM {} WHERE 1=0"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} {} "
INSERT_TABLE_SQL = "INSERT INTO {} SELECT * FROM {} "
DROP_TABLE_SQL = "DROP TABLE {}"
GRANT_SQL_ENGINEERING = "GRANT SELECT ON TABLE {} TO ROLE ENGINEERING"
GRANT_SQL_DATA = "GRANT SELECT ON TABLE {} TO ROLE DATA"
GRANT_SQL_YM = "GRANT SELECT ON TABLE {} TO ROLE YIELD_MANAGEMENT"
GRANT_SQL_BI = "GRANT SELECT ON TABLE {} TO ROLE BI_TEAM"
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=db_name,
                      schema=schema_name)


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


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


def _snowflake_insert_table_from_transform_query(table):
    staging_table = db_name + "." + staging_schema_name + "." + table
    final_table = db_name + "." + schema_name + "." + table
    dir_path = os.path.dirname(os.path.realpath(__file__))
    transform_sql_dir_path = "queries/" + table.lower() + ".sql"
    transform_sql_template = _read_file(dir_path, transform_sql_dir_path)
    transform_sql = jinja2.Template(transform_sql_template).render(prod_repl_db=PROD_REPL_DB.lower(), rmp_db=db_name.lower())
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

    # for table history/ snapshot versions: rmp-snowflake-archive job RDS_SYNC schema, not keeping history of this table is intentional, ask D-Eng:Binay for context
    truncate_final_table_sql = TRUNCATE_TABLE_SQL.format(final_table)
    LOG.info("Executing... %s", truncate_final_table_sql)
    DWH.execute(truncate_final_table_sql)
    LOG.info("Truncated... final table... " + final_table)

    insert_table_staging_to_final_sql = INSERT_TABLE_SQL.format(final_table, staging_table)
    LOG.info("Executing... %s", insert_table_staging_to_final_sql)
    DWH.execute(insert_table_staging_to_final_sql)
    LOG.info("Final table... " + final_table + " updated... " + str(execution_timestamp))

    DWH.execute(truncate_table_sql)  # finally staging table is blank
    DWH.execute(GRANT_SQL_YM.format(final_table))
    DWH.execute(GRANT_SQL_ENGINEERING.format(final_table))
    DWH.execute(GRANT_SQL_DATA.format(final_table))
    DWH.execute(GRANT_SQL_BI.format(final_table))
    LOG.info("updates completed for... " + final_table + " date : " + str(execution_date))


table_names = [
    {
        'tbl_name': 'covid_booking_progress'
    }
]


def main():
    LOG.info("Starting...  Covid Booking Progress ...  _env__ " + str(db_name) + " | " + str(execution_timestamp))
    for table in table_names:
        table_nm = table['tbl_name'].upper()
        s3_file_key = S3_BUCKET + "/" + S3_FOLDER_LVL1 + "/" + S3_FOLDER_LVL2.format(db_name.lower(), S3_FOLDER_LVL1, table['tbl_name']) + "/" + str(
            execution_date) + "/" + table_nm.lower() + "_" + str(execution_timestamp) + "_"
        dir_path = os.path.dirname(os.path.realpath(__file__))
        transform_query_path = "queries/" + table_nm.lower() + ".sql"
        transform_read_file_ = _read_file(dir_path, transform_query_path)
        transform_query = jinja2.Template(transform_read_file_).render(prod_repl_db=PROD_REPL_DB.lower(), rmp_db=db_name.lower())
        _snowflake_insert_table_from_transform_query(table=table_nm)
        _archive_results_to_s3(query=transform_query,
                               s3_key=s3_file_key)
        LOG.info("Proceed... next table...")

    LOG.info("All Done ;-)")


if __name__ == '__main__':
    main()
