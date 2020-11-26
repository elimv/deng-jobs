import os
import uuid
from datetime import date, timedelta

from pandas.io.formats.style import jinja2
from dengbase.aws.s3_hook import S3Hook
from dengbase.util import Util


LOCAL_FILENAME = 'staging_file.csv'


class PricingAggregationJob:

    LOG = Util.get_logger(__name__)

    def __init__(self, flatbook_db, pricing_db, job_name, is_prod=False):
        self._flatbook_db = flatbook_db
        self._pricing_db = pricing_db
        self._s3_hook = S3Hook()
        self._job_name = job_name
        self._is_prod = is_prod
        if self._is_prod:
            self._s3_bucket = 'sonder-datalake-prod'
        else:
            self._s3_bucket = 'sonder-datalake-dev'

    def _generate_s3_key(self, snapshot_date):
        return "rm_platform_{}/{}/{}.csv".format(
            self._job_name,
            snapshot_date,
            uuid.uuid4())

    def _load_file_to_s3(self, snapshot_date, s3_key):
        self.LOG.info("Loading {} to S3 at location {}/{}...".format(self._job_name, self._s3_bucket, s3_key))

        query = self._get_sql_query_from_file(self._job_name + "_load_to_staging.sql")
        query = jinja2.Template(query).render(
            snapshot_date=snapshot_date
        )
        self._flatbook_db.copy_expert(query, LOCAL_FILENAME)
        self._s3_hook.load_file(filename=LOCAL_FILENAME,
                                key=s3_key,
                                bucket_name=self._s3_bucket,
                                replace=True
                                )

    def _write_file_from_s3_to_staging_table(self, s3_key):
        self.LOG.info("Writing {} from S3 to staging table...".format(self._job_name))

        self._s3_hook.download_file(bucket_name=self._s3_bucket,
                                    key=s3_key,
                                    download_file=LOCAL_FILENAME)

        self._pricing_db.execute(self._get_sql_query_from_file(self._job_name + "_truncate_staging.sql"))
        self._pricing_db.copy_expert(self._get_sql_query_from_file(self._job_name + "_insert_to_staging.sql"),
                                     'staging_file.csv')

    def _truncate_and_load_from_staging_table(self, snapshot_date):
        self.LOG.info("Writing from staging table to {} table...".format(self._job_name))

        query = self._get_sql_query_from_file(self._job_name + "_truncate_and_load_staging.sql")
        query = jinja2.Template(query).render(
            snapshot_date=snapshot_date
        )
        self._pricing_db.execute(query)

    @staticmethod
    def _get_sql_query_from_file(file_name):
        dir_path = os.path.dirname(os.path.realpath(__file__)) + "/" + "queries"
        with open("{}/{}".format(dir_path, file_name)) as f:
            output = f.read()
        return output

    def _perform_job(self, snapshot_date):
        s3_key = self._generate_s3_key(snapshot_date)
        self._load_file_to_s3(snapshot_date, s3_key)
        self._write_file_from_s3_to_staging_table(s3_key)
        self._truncate_and_load_from_staging_table(snapshot_date)

    def run(self):
        today = date.today()
        self._perform_job(today - timedelta(days=1))

        # we populate the table with today's snapshot so when a new day begins we have historical data even before
        # the job completes
        self._perform_job(today)
