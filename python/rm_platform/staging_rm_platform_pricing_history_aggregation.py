import os
import uuid
from datetime import date

from pandas.io.formats.style import jinja2
from postgres_hook import PostgresHook
from s3_hook import S3Hook
from util import Util

LOG = Util.get_logger(__name__)

FLATBOOK_RO_DB = PostgresHook(
    login=os.environ['FLATBOOK_DB_USER'],
    password=os.environ['FLATBOOK_DB_PASSWORD'],
    host="flatbook-staging-1.c9kcyfjaks9s.us-east-1.rds.amazonaws.com",
    schema='d81cq7rd6tfo76',
    port="5432")

PRICING_DB = PostgresHook(
    login=os.environ['PRICING_DB_USER'],
    password=os.environ['PRICING_DB_PASSWORD'],
    host="pricing-staging-1.c9kcyfjaks9s.us-east-1.rds.amazonaws.com",
    schema='sonder_pricing_staging',
    port="5432")

SNAPSHOT_DATE = date.today()

S3_HOOK = S3Hook()
S3_BUCKET = "sonder-pricing-jobs"
S3_KEY = "deng_jobs/pricing_history_aggregation/{}/{}.csv".format(SNAPSHOT_DATE, uuid.uuid4())
LOCAL_FILENAME = 'staging_file.csv'


def _load_file_to_s3():
    LOG.info("Loading aggregated price histories to S3...")

    query = _get_sql_query_from_file("pricing_history_load_to_staging.sql")
    query = jinja2.Template(query).render(
        snapshot_date=SNAPSHOT_DATE
    )
    FLATBOOK_RO_DB.copy_expert(query, LOCAL_FILENAME)
    S3_HOOK.load_file(filename=os.path.dirname(os.path.realpath(__file__)) + '/' + LOCAL_FILENAME,
                      key=S3_KEY,
                      bucket_name=S3_BUCKET,
                      replace=True
                      )


def _write_file_from_s3_to_staging_table():
    LOG.info("Writing aggregated price histories from S3 to staging table...")
    S3_HOOK.download_file(bucket_name=S3_BUCKET,
                          key=S3_KEY,
                          download_file=LOCAL_FILENAME)
    PRICING_DB.execute(_get_sql_query_from_file("pricing_history_truncate_staging.sql"))
    PRICING_DB.copy_expert(_get_sql_query_from_file("pricing_history_insert_to_staging.sql"), 'staging_file.csv')


def _truncate_and_load_from_staging_table():
    LOG.info("Writing aggregated price histories from staging table to pricing_history_aggregation table...")
    S3_HOOK.download_file(bucket_name=S3_BUCKET,
                          key=S3_KEY,
                          download_file=LOCAL_FILENAME)
    query = _get_sql_query_from_file("pricing_history_truncate_and_load_staging.sql")
    query = jinja2.Template(query).render(
        snapshot_date=SNAPSHOT_DATE
    )
    PRICING_DB.execute(query)


def _get_sql_query_from_file(file_name):
    dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries_stg"
    sql_file = os.path.join(os.path.dirname(__file__), file_name)
    with open("{}/{}".format(dir_path, sql_file)) as f:
        output = f.read()
    return output


def main():
    _load_file_to_s3()
    _write_file_from_s3_to_staging_table()
    _truncate_and_load_from_staging_table()


main()
