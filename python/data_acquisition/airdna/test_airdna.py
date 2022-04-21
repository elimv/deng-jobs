import click
import datetime
import os
import subprocess
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from typing import Dict, Tuple

from python.iadb.utils import S3Location, push_file_to_s3

logger = Util.get_logger(__name__)
database_name = "DWH_DEV"
s3_bucket = "sonder-datalake-prod"
s3_prefix = "airdna/working_dev"
table_postfix = datetime.datetime.now().strftime("%Y_%m_%d")


class AirDNAEndToEndTest:
    def __init__(
        self,
        file_type: str,
        market_type: str,
        table_names: Dict[str, Tuple],
        notebook: str,
    ):
        self.file_type = file_type
        self.market_type = market_type
        self.table_names = table_names
        self.notebook_file = notebook
        self.sonder_snowflake = self._get_snowflake_connection()

    def _get_snowflake_connection(self):
        return SonderSnowflake(
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            warehouse="data_etl",
            account="yq44389.us-east-1",
            role="DATA",
        )

    def _remove_test_file_from_s3(self, file_name: str):
        key = f"{s3_prefix}/{self.file_type}/{file_name}"
        s3 = S3Hook()
        s3.delete_objects(bucket=s3_bucket, keys=key)

    def _upload_test_data_to_s3(self, file_name: str):
        filepath = os.path.join(os.path.dirname(__file__))
        full_path = os.path.join(filepath, f"data/{self.file_type}", file_name)
        destination = S3Location(
            bucket=s3_bucket,
            key=f"{s3_prefix}/{self.file_type}/{file_name}",
        )
        logger.info(f"Upload file: {full_path} to s3 at {destination.bucket}:{destination.key}")
        push_file_to_s3(full_path, destination)

    def _get_list_csv_files_per_file_type(self):
        cdir = os.path.join(os.path.dirname(__file__))
        data_directory = os.path.join(cdir, f"data/{self.file_type}")
        only_csv_file = [
            f
            for f in os.listdir(data_directory)
            if os.path.isfile(os.path.join(data_directory, f)) and f.endswith(".csv")
        ]
        return only_csv_file

    def _generate_test_table(self, table_name: str):
        target_table_name = table_name + table_postfix
        create_table_sql = f"CREATE TABLE {target_table_name} LIKE {table_name}"
        self.sonder_snowflake.execute(create_table_sql)
        logger.info(f"Create test table: {target_table_name}")

    def _generate_test_markets(self):
        logger.info("Create mock markets")
        target_table = self.table_names["market_table"][0] + table_postfix
        test_markets = ["detroit", "victoria"]  # smallest dataset
        for market in test_markets:
            insert_row = (
                f"INSERT INTO {target_table} (FILE_TYPE, NAME) "
                f"SELECT '{self.market_type}', '{market}'"
            )
            self.sonder_snowflake.execute(insert_row)

    def _count_row(self, table_name: str):
        table_name = table_name + table_postfix
        query = f"SELECT COUNT(*) FROM {table_name}"
        result = self.sonder_snowflake.query_to_df(query)
        return result.loc[0, "COUNT(*)"]

    def _count_row_latest_table(self):
        return self._count_row(self.table_names["latest_table"][0])

    def _count_row_main_table(self):
        return self._count_row(self.table_names["main_table"][0])

    def _validate_main_table(self):
        cnt_row = self._count_row_main_table()
        print(f"Main table count is {cnt_row}")
        expected_count = self.table_names["main_table"][1]
        if expected_count != cnt_row:
            return (
                f"Expect total rows in main table is {expected_count} "
                f"but actual count is {cnt_row}.\n"
            )
        return ""

    def _validate_latest_table(self):
        cnt_row = self._count_row_latest_table()
        print(f"Latest table count is {cnt_row}")
        expected_count = self.table_names["latest_table"][1]
        if expected_count != cnt_row:
            return (
                f"Expect total rows in latest table is {expected_count} "
                f"but actual count is {cnt_row}.\n"
            )
        return ""

    def _validate_row_count(self):
        error = self._validate_main_table()
        error += self._validate_latest_table()
        if error:
            raise ValueError(error)

    def generate_test_tables(self):
        for table in self.table_names.values():
            self._generate_test_table(table[0])
        self._generate_test_markets()

    def upload_test_files_to_s3(self):
        csv_files = self._get_list_csv_files_per_file_type()
        for csv_file in csv_files:
            self._upload_test_data_to_s3(csv_file)

    def remove_test_files_from_s3(self):
        csv_files = self._get_list_csv_files_per_file_type()
        for csv_file in csv_files:
            self._remove_test_file_from_s3(csv_file)

    def drop_tables(self):
        for table in self.table_names.values():
            target_table = table[0] + table_postfix
            drop_sql = f"DROP TABLE IF EXISTS {target_table}"
            self.sonder_snowflake.execute(drop_sql)
            logger.info(f"Drop test table {target_table}")

    def prepare_test_environment(self):
        logger.info("Begin creating test environment")
        self.upload_test_files_to_s3()
        self.generate_test_tables()

    def clean_up(self):
        logger.info("Begin tearing down test environment")
        self.remove_test_files_from_s3()
        self.drop_tables()

    def validate(self):
        logger.info("Begin validate result")
        self._validate_row_count()

    def execute_notebook(self, env: str = "dev"):
        completed_process = subprocess.run(
            [
                "python",
                "python/data_acquisition/airdna/raw_data_ingestion.py",
                self.notebook_file,
                env,
            ]
        )
        completed_process.check_returncode()

    def run(self):
        try:
            self.prepare_test_environment()
            self.execute_notebook()
            self.validate()
        except Exception as e:
            logger.error(str(e))
        finally:
            self.clean_up()


daily_property_table_config = {
    "main_table": (f"{database_name}.AIRDNA.daily_properties_new", 9876),
    "latest_table": (f"{database_name}.AIRDNA.daily_properties_new_latest", 9876),
    "data_job_history_table": (f"{database_name}.AIRDNA_MONITORING.data_job_history", 2),
    "market_table": (f"{database_name}.AIRDNA_MONITORING.markets", 2),
}

daily_calendar_table_config = {
    "main_table": (f"{database_name}.AIRDNA.daily_calendars_new", 1342946),
    "latest_table": (f"{database_name}.AIRDNA.daily_calendars_new_latest", 1342946),
    "data_job_history_table": (f"{database_name}.AIRDNA_MONITORING.data_job_history", 0),
    "market_table": (f"{database_name}.AIRDNA_MONITORING.markets", 0),
}

monthly_extended_table_config = {
    "main_table": (f"{database_name}.AIRDNA.extended_properties", 1548),
    "latest_table": (f"{database_name}.AIRDNA.extended_properties_latest", 1548),
    "data_job_history_table": (f"{database_name}.AIRDNA_MONITORING.data_job_history", 0),
    "market_table": (f"{database_name}.AIRDNA_MONITORING.markets", 0),
}

monthly_performance_table_config = {
    "main_table": (f"{database_name}.AIRDNA.monthly_performance_new", 2055),
    "latest_table": (f"{database_name}.AIRDNA.monthly_performance_new_latest", 2055),
    "data_job_history_table": (f"{database_name}.AIRDNA_MONITORING.data_job_history", 0),
    "market_table": (f"{database_name}.AIRDNA_MONITORING.markets", 0),
}


def daily_property_test():
    daily = AirDNAEndToEndTest(
        file_type="daily_properties_new",
        market_type="daily_properties",
        table_names=daily_property_table_config,
        notebook="daily_properties_import.txt",
    )
    daily.run()


def daily_calendar_test():

    calendar = AirDNAEndToEndTest(
        file_type="daily_calendars_new",
        market_type="calendar_snapshots",
        table_names=daily_calendar_table_config,
        notebook="daily_calendars_import.txt",
    )
    calendar.run()


def monthly_extended_test():
    monthly_extended = AirDNAEndToEndTest(
        file_type="monthly_extended_properties",
        market_type="monthly_extended_properties",
        table_names=monthly_extended_table_config,
        notebook="monthly_extended_properties_import.txt",
    )
    monthly_extended.run()


def monthly_performance_test():

    monthly_performance = AirDNAEndToEndTest(
        file_type="monthly_performance",
        market_type="monthly_performance",
        table_names=monthly_performance_table_config,
        notebook="monthly_performance_import.txt",
    )
    monthly_performance.run()


@click.command("Command to run AirDNA data ingestion from end to end in dev environment")
@click.argument("job_name")
def test(job_name):
    job = eval(job_name)
    job()


if __name__ == "__main__":
    test()
