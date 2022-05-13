import os
import pandas as pd
import re
import subprocess
import sys
import uuid
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from typing import Dict, List

from python.data_acquisition.airdna.display import display_validation_results
from python.data_acquisition.airdna.validator import (
    DataValidation,
    ValidationOutcome,
    ValidationResult,
)
from python.iadb.utils import S3Location, push_file_to_s3

date_match_pattern = r"^.*_(?P<date>[0-9-]{10})\.csv$"
database_name = "DWH_DEV"
s3_bucket = "sonder-datalake-development"
s3_prefix = "airdna/working"
s3_archive_prefix = "airdna/archive/raw"
table_suffix = "_" + str(uuid.uuid4()).replace("-", "")
logger = Util.get_logger(__name__)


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

    def _get_archive_prefix(self, file_name: str):
        file_name = os.path.basename(file_name)
        result = re.search(date_match_pattern, file_name)
        if not result:
            raise ValueError(f"Invalid test file '{file_name}'")
        date = result["date"]
        return f"{s3_archive_prefix}/{self.file_type}/{date}/{file_name}"

    def _get_working_prefix(self, file_name: str):
        file_name = os.path.basename(file_name)
        return f"{s3_prefix}/{self.file_type}/{file_name}"

    def _remove_test_file_from_s3(self, file_name: str):
        s3 = S3Hook()
        archive_key = self._get_archive_prefix(file_name)
        working_key = self._get_working_prefix(file_name)
        s3.delete_objects(bucket=s3_bucket, keys=archive_key)
        s3.delete_objects(bucket=s3_bucket, keys=working_key)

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
        logger.info("Populate data to latest table")
        latest_table = self.config["tables"]["latest_table"]
        table = latest_table.split(".")
        table_config = {
            "database": table[0],
            "schema": table[1],
            "tablename": table[2] + table_suffix,
        }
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

    def prepare_test_environment(self):
        logger.info("Begin creating test environment")
        self.upload_test_files_to_s3()
        self.generate_test_tables()

    def clean_up(self):
        logger.info("Begin tearing down test environment")
        self.drop_tables()
        self.remove_test_files_from_s3()

    def validate_archive_logic(self):
        csv_files = self._get_list_csv_files_per_file_type()
        s3 = S3Hook()
        validate_s3_results = []
        for file_name in csv_files:
            key = self._get_archive_prefix(file_name)
            if not s3.check_for_key(key, bucket_name=s3_bucket):
                validate_s3_results.append(
                    ValidationResult(
                        outcome=ValidationOutcome.ERROR,
                        message_lines=[f"Archive validation failed due to {key} doesn't exist"],
                    )
                )
        return validate_s3_results

    def validate(self):
        logger.info("Begin validate result")
        validate_config = self.config.get("validations", [])
        validate = DataValidation(self.sonder_snowflake, validate_config)
        data_validate_result = validate.validate()
        s3_validate_result = self.validate_archive_logic()
        validate_result = data_validate_result + s3_validate_result
        display_validation_results(validate_result)
        error = 0
        for result in validate_result:
            if result.outcome == ValidationOutcome.ERROR:
                error += 1
        return error

    def execute_py_file(self):
        completed_process = subprocess.run(
            [
                "python",
                "python/data_acquisition/airdna/raw_data_ingestion.py",
                f"--script-to-run={self.python_filename}",
                f"--bucket={s3_bucket}",
                f"--database={database_name}",
                f"--table-suffix={table_suffix}",
                "--dev",
            ]
        )
        completed_process.check_returncode()

    def run(self):
        exit_code = 0
        last_exception = None
        try:
            self.prepare_test_environment()
            self.execute_py_file()
            exit_code = self.validate()
        except Exception as e:
            logger.error(str(e))
            last_exception = e
        finally:
            self.clean_up()
            if last_exception:
                raise last_exception
            sys.exit(exit_code)
