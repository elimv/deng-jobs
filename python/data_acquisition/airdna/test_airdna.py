import click
import os
import pandas as pd
import subprocess
import sys
import uuid
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from typing import Dict, List

from python.data_acquisition.airdna.display import display_validation_results
from python.data_acquisition.airdna.validator import DataValidation, ValidationOutcome
from python.iadb.utils import S3Location, push_file_to_s3

logger = Util.get_logger(__name__)
database_name = "DWH_DEV"
s3_bucket = "sonder-datalake-development"
s3_prefix = "airdna/working"
table_suffix = "_" + str(uuid.uuid4()).replace("-", "")


class AirDNAEndToEndTest:
    def __init__(
        self,
        file_type: str,
        market_type: str,
        config: Dict[str, Dict],
        python_filename: str,
    ):
        self.file_type = file_type
        self.market_type = market_type
        self.config = config
        self.python_filename = python_filename
        self.sonder_snowflake = self._get_snowflake_connection()

    def _get_snowflake_connection(self) -> SonderSnowflake:
        return SonderSnowflake(
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            warehouse="data_etl",
            account="yq44389.us-east-1",
            role="DATA",
        )

    def _remove_test_file_from_s3(self, file_name: str):
        _, tail = os.path.split(file_name)
        key = f"{s3_prefix}/{self.file_type}/{tail}"
        s3 = S3Hook()
        s3.delete_objects(bucket=s3_bucket, keys=key)

    def _upload_test_data_to_s3(self, file_name: str):
        _, tail = os.path.split(file_name)
        destination = S3Location(
            bucket=s3_bucket,
            key=f"{s3_prefix}/{self.file_type}/{tail}",
        )
        logger.info(f"Upload file: {tail} to s3 at {destination.bucket}:{destination.key}")
        push_file_to_s3(file_name, destination)

    def _get_list_csv_files_per_file_type(self) -> List[str]:
        cdir = os.path.join(os.path.dirname(__file__))
        data_directory = os.path.join(cdir, f"data/{self.file_type}")
        only_csv_file = [
            os.path.join(data_directory, f)
            for f in os.listdir(data_directory)
            if os.path.isfile(os.path.join(data_directory, f)) and f.endswith(".csv")
        ]
        return only_csv_file

    def _generate_test_table(self, table_name: str):
        target_table_name = table_name + table_suffix
        create_table_sql = f"CREATE TABLE {target_table_name} LIKE {table_name}"
        self.sonder_snowflake.execute(create_table_sql)
        logger.info(f"Create test table: {target_table_name}")

    def _generate_latest_data(self, latest_data: str):
        logger.info("Populate date to latest table")
        latest_table = self.config["tables"]["latest_table"]
        table = latest_table.split(".")
        table_config = {
            "database": table[0],
            "schema": table[1],
            "tablename": table[2] + table_suffix,
        }
        logger.info(table_config)
        df = pd.read_csv(latest_data)
        df.columns = df.columns.str.upper()
        if "PARSED_AMENITY" in df.columns:
            df = df.drop("PARSED_AMENITY", 1)
        self.sonder_snowflake.insert_from_df(
            df, table_config, override_database=True, if_exists="append"
        )

    def _generate_test_markets(self):
        logger.info("Create mock markets")
        target_table = self.config["tables"]["market_table"] + table_suffix
        test_markets = ["detroit", "victoria"]  # smallest dataset
        for market in test_markets:
            insert_row = (
                f"INSERT INTO {target_table} (FILE_TYPE, NAME) "
                f"SELECT '{self.market_type}', '{market}'"
            )
            self.sonder_snowflake.execute(insert_row)

    def generate_test_tables(self):
        for table in self.config["tables"].values():
            self._generate_test_table(table)
        self._generate_test_markets()
        cdir = os.path.join(os.path.dirname(__file__))
        latest_data = os.path.join(cdir, "data", f"{self.file_type}_latest.csv")
        self._generate_latest_data(latest_data)

    def upload_test_files_to_s3(self):
        csv_files = self._get_list_csv_files_per_file_type()
        for csv_file in csv_files:
            self._upload_test_data_to_s3(csv_file)

    def remove_test_files_from_s3(self):
        logger.info("Begin removing s3 files.")
        csv_files = self._get_list_csv_files_per_file_type()
        for csv_file in csv_files:
            self._remove_test_file_from_s3(csv_file)

    def drop_tables(self):
        for key, table in self.config["tables"].items():
            target_table = table + table_suffix
            drop_sql = f"DROP TABLE IF EXISTS {target_table}"
            logger.info(f"start executing this sql: {drop_sql}")
            self.sonder_snowflake.execute(drop_sql)
            logger.info(f"Drop test table {target_table}")
            if key in ("main_table", "latest_table"):
                drop_staging_table_sql = f"DROP TABLE IF EXISTS {target_table}_staging"
                logger.info(f"start executing this sql: {drop_staging_table_sql}")
                self.sonder_snowflake.execute(drop_staging_table_sql)
            logger.info(f"Drop test table {target_table}_staging")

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
        validate_config = self.config.get("validations", [])
        validate = DataValidation(self.sonder_snowflake, validate_config)
        validate_result = validate.validate()
        display_validation_results(validate_result)
        error = 0
        for result in validate_result:
            if result.outcome == ValidationOutcome.ERROR:
                error += 1
        return error

    def execute_notebook(self, env: str = "dev"):
        completed_process = subprocess.run(
            [
                "python",
                "python/data_acquisition/airdna/raw_data_ingestion.py",
                self.python_filename,
                env,
                s3_bucket,
                table_suffix,
            ]
        )
        completed_process.check_returncode()

    def run(self):
        exit_code = 0
        last_exception = None
        try:
            self.prepare_test_environment()
            self.execute_notebook()
            exit_code = self.validate()
        except Exception as e:
            logger.error(str(e))
            last_exception = e
        finally:
            self.clean_up()
            if last_exception:
                raise last_exception
            sys.exit(exit_code)


daily_property_config = {
    "tables": {
        "main_table": f"{database_name}.AIRDNA.daily_properties_new",
        "latest_table": f"{database_name}.AIRDNA.daily_properties_new_latest",
        "data_job_history_table": f"{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": f"{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "sql": f"SELECT COUNT(*) as cnt "
            f"FROM {database_name}.AIRDNA.daily_properties_new{table_suffix}",
            "expected": 9876,
        },
        {
            "name": "Validate total rows count in latest table",
            "sql": f"SELECT COUNT(*) as cnt "
            f"FROM {database_name}.AIRDNA.daily_properties_new_latest{table_suffix}",
            "expected": 9876,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt "
            f"FROM {database_name}.AIRDNA.daily_properties_new_latest{table_suffix}"
            f" WHERE property_id='ab-4958963-fake-id' AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-21934896"
            " where number of review is changed from 70 to 74",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_properties_new_latest{table_suffix}"
            f" WHERE property_id='ab-21934896' AND number_of_reviews=74"
            f" AND snapshot_date='2022-04-18'",
            "expected": 1,
        },
    ],
}

daily_calendar_config = {
    "tables": {
        "main_table": f"{database_name}.AIRDNA.daily_calendars_new",
        "latest_table": f"{database_name}.AIRDNA.daily_calendars_new_latest",
        "data_job_history_table": f"{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": f"{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_calendars_new{table_suffix}",
            "expected": 1342946,
        },
        {
            "name": "Validate total rows count in latest table",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_calendars_new_latest{table_suffix}",
            "expected": 1342947,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_calendars_new_latest{table_suffix}"
            f" WHERE property_id='ab-10075769-fake-id' AND target_date='2022-04-26'"
            f" AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-10075769 "
            "and target_date 2022-04-26 where PRICE_USD is changed from 50 to 52 ",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_calendars_new_latest{table_suffix}"
            f" WHERE property_id='ab-10075769' AND target_date='2022-04-26' AND PRICE_USD=52"
            f" AND snapshot_date='2022-04-18'",
            "expected": 1,
        },
    ],
}

monthly_extended_config = {
    "tables": {
        "main_table": f"{database_name}.AIRDNA.extended_properties",
        "latest_table": f"{database_name}.AIRDNA.extended_properties_latest",
        "data_job_history_table": f"{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": f"{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.extended_properties{table_suffix}",
            "expected": 1548,
        },
        {
            "name": "Validate total rows count in latest table "
            "which is all new data + 1 fake property",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.extended_properties_latest{table_suffix}",
            "expected": 1549,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.extended_properties_latest{table_suffix}"
            f" WHERE property_id='ab-41168-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-41168"
            " where MAX_GUESTS is changed from 2 to 3 ",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.extended_properties_latest{table_suffix}"
            f" WHERE property_id='ab-41168' AND MAX_GUESTS=3"
            f" AND snapshot_date='2022-03-17'",
            "expected": 1,
        },
    ],
}

monthly_performance_config = {
    "tables": {
        "main_table": f"{database_name}.AIRDNA.monthly_performance_new",
        "latest_table": f"{database_name}.AIRDNA.monthly_performance_new_latest",
        "data_job_history_table": f"{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": f"{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new{table_suffix}",
            "expected": 2055,
        },
        {
            "name": "Validate total rows count in latest table"
            " which is all new data + 1 fake property",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new_latest{table_suffix}",
            "expected": 2056,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new_latest{table_suffix}"
            f" WHERE property_id='ab-13752769-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-13752769"
            " where OCCUPANCY_RATE is changed from 2 to 0 ",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new_latest{table_suffix}"
            f" WHERE property_id='ab-13752769' AND OCCUPANCY_RATE=0"
            f" AND snapshot_date='2022-03-17'",
            "expected": 1,
        },
    ],
}


def daily_property_test():
    daily = AirDNAEndToEndTest(
        file_type="daily_properties_new",
        market_type="daily_properties",
        config=daily_property_config,
        python_filename="daily_properties_import.py",
    )
    daily.run()


def daily_calendar_test():

    calendar = AirDNAEndToEndTest(
        file_type="daily_calendars_new",
        market_type="calendar_snapshots",
        config=daily_calendar_config,
        python_filename="daily_calendars_import.py",
    )
    calendar.run()


def monthly_extended_test():
    monthly_extended = AirDNAEndToEndTest(
        file_type="monthly_extended_properties",
        market_type="monthly_extended_properties",
        config=monthly_extended_config,
        python_filename="monthly_extended_properties_import.py",
    )
    monthly_extended.run()


def monthly_performance_test():

    monthly_performance = AirDNAEndToEndTest(
        file_type="monthly_performance",
        market_type="monthly_performance",
        config=monthly_performance_config,
        python_filename="monthly_performance_import.py",
    )
    monthly_performance.run()


@click.command("Command to run AirDNA data ingestion from end to end in dev environment")
@click.argument("job_name")
def test(job_name):
    job = eval(job_name)
    job()


if __name__ == "__main__":
    test()
