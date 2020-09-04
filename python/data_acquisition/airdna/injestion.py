import os
import json
import logging
from dengbase import table_schema
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake

## get from deng-base
LOG = logging.getLogger(__name__)


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


s3_connection = S3Hook()
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='airdna')  # TODO: need to fill in priv_key_info

LOG = logging.getLogger(__name__)
BUCKET_NAME = 'sonder-ds-datalake'
FILE_KEY = "datalake-dev/airdna/"

EXECUTION_TASKS = [{
    'dwh_table': 'airdna_airflow.daily_calendars',
    'files_key': 'daily_calendars_airflow',
    'schema': 'schemas/daily_calendars.json'
}, {
    'dwh_table': 'airdna_airflow.daily_properties',
    'files_key': 'daily_properties_airflow',
    'schema': 'schemas/daily_properties.json'
}, {
    'dwh_table': 'airdna_airflow.daily_calendars_new',
    'files_key': 'daily_calendars_new_airflow',
    'schema': 'schemas/daily_calendars_new.json'
}, {
    'dwh_table': 'airdna_airflow.daily_properties_new',
    'files_key': 'daily_properties_new_airflow',
    'schema': 'schemas/daily_properties_new.json'
}, {
    'dwh_table': 'airdna_airflow.monthly_performance',
    'files_key': 'monthly_performance_airflow',
    'schema': 'schemas/monthly_performance.json'
}, {
    'dwh_table': 'airdna_airflow.historic_bookings',
    'files_key': 'monthly_historic_bookings_airflow',
    'schema': 'schemas/historic_bookings.json'
}, {
    'dwh_table': 'airdna_airflow.extended_properties',
    'files_key': 'monthly_extended_properties_airflow',
    'schema': 'schemas/extended_properties.json'
}]


def main():
    # for each execution task
    for task in EXECUTION_TASKS:
        s3_file_key_full = FILE_KEY + task['files_key'] + '/working'
        LOG.info("Working on s3_key: " + str(s3_file_key_full))

        namespace, table = task['dwh_table'].split('.')
        latest_table = table + "_latest"
        schema_path = task['schema']

        print("Working on namespace: ")
        print(namespace)
        print("Working on table: ")
        print(table)

        dir_path = os.path.dirname(os.path.realpath(__file__))
        schema_json = json.loads(read_file(dir_path, schema_path))
        schema = table_schema.TableSchema.from_dict(schema_json)
        print(schema)
        staging_namespace = 'staging'
        staging_table = 'airdna_' + table + '_staging_airflow'
        staging_schema = schema.get_copy(name=staging_table,
                                         namespace=staging_namespace)
        staging_schema.columns = [
            c for c in staging_schema.columns if c[0] != 'REPORT_DATE'
        ]
        print(staging_schema)
        staging_schema.metadata = {}
        #latest_table_schema.columns.append(['snapshot_date', 'date'])
        latest_table_schema = None
        for s3_key in s3_connection.list_keys(BUCKET_NAME,
                                              prefix=s3_file_key_full):
            report_date = s3_key.split("_")[-1].split(".")[0]
            try:
                # only work on csv files
                if not s3_key.endswith(".csv"):
                    print(s3_key + " doesn't end with .csv. Skipping")
                    continue
                # set up staging table
                print(s3_key)

                print("Creating and clearing staging table")
                DWH.create_table(staging_schema, if_not_exists=True)
                DWH.truncate_table(staging_schema)

                # upload the files into relavant staging table w/ out the report_date column
                DWH.load_csv_from_s3(staging_schema,
                                     s3_bucket=BUCKET_NAME,
                                     s3_key=s3_key,
                                     file_format='DWH.STAGING.AIRDNA_ETL',
                                     on_error='continue',
                                     date_format='AUTO',
                                     time_format='AUTO')
                print(s3_key)
                print(report_date)
                DWH.execute_sql("""
                insert into {namespace}.{table} (
                    select *
                        , CAST('{yyyy_mm_dd}' as date) as report_date
                    from {staging_namespace}.{staging_table}
                );
                """.format(namespace=namespace,
                           table=table,
                           staging_namespace=staging_namespace,
                           staging_table=staging_table,
                           yyyy_mm_dd=report_date))

                s3_connection.copy_object(
                    BUCKET_NAME, s3_key, BUCKET_NAME,
                    s3_key.replace("working",
                                   "done/report_date={}").format(report_date))
                s3_connection.delete_object(BUCKET_NAME, s3_key)
                LOG.info("Move to new dest")
            except Exception as e:
                print("Moving to file to failed")
                print("FIX THIS .. MOVING FAILING")
                s3_connection.copy_object(
                    BUCKET_NAME, s3_key, BUCKET_NAME,
                    s3_key.replace(
                        "working/",
                        "failed/report_date={}/").format(report_date)) + "/"
                s3_connection.delete_object(BUCKET_NAME, s3_key)
                raise e
        break
    LOG.info("All done :D")


if __name__ == '__main__':
    main()
