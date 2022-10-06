import os
import pandas as pd
import re
import subprocess
import sys
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from snowflake.connector import pandas_tools
from snowflake.connector.connection import EXTERNAL_BROWSER_AUTHENTICATOR
from typing import Any, Dict, List

from python.data_acquisition.airdna import queries
from python.data_acquisition.airdna.display import display_validation_results
from python.data_acquisition.airdna.validator import (
    DataValidation,
    ValidationOutcome,
    ValidationResult,
)
from python.iadb.utils import S3Location, push_file_to_s3

SOURCE_DATABASE = "DWH"
DATE_MATCH_PATTERN = r"^.*_(?P<date>[0-9-]{10})\.csv$"
S3_BUCKET = "sonder-datalake-development"
S3_PREFIX = "airdna/working"
S3_ARCHIVE_PRIFIX = "airdna/archive/raw"
WAREHOUSE = "AIRDNA_TESTING"
ENVIRONMENT_CREATOR_ROLE = "airdna_test_environment_creator"
AIRDNA_RUNNER_ROLE = "airdna_test_runner"
TEST_MARKETS = ["detroit", "victoria"]  # smallest dataset

logger = Util.get_logger(__name__)


class AirDNAEndToEndTest:
    def __init__(
        self,
        database_name: str,
        file_type: str,
        market_type: str,
        config: Dict[str, Any],
        python_filename: str,
    ):
        self.file_type = file_type
        self.market_type = market_type
        self.config = config
        self.python_filename = python_filename
        self.test_database_name = database_name
        self.environment_snowflake = self._get_snowflake_connection(ENVIRONMENT_CREATOR_ROLE)
        self.sonder_snowflake = self._get_snowflake_connection(AIRDNA_RUNNER_ROLE)

    def _get_snowflake_connection(self, role: str) -> SonderSnowflake:
        return SonderSnowflake(
            user=os.environ["AIRDNA_TEST_SNOWFLAKE_USER"],
            warehouse="AIRDNA_TESTING",
            database=self.test_database_name,
            schema="airdna",
            account="yq44389.us-east-1",
            role=role,
            authenticator=EXTERNAL_BROWSER_AUTHENTICATOR,
        )

    def _get_archive_prefix(self, file_name: str) -> str:
        file_name = os.path.basename(file_name)
        result = re.search(DATE_MATCH_PATTERN, file_name)
        if not result:
            raise ValueError(f"Invalid test file '{file_name}'")
        date = result["date"]
        return f"{S3_ARCHIVE_PRIFIX}/{self.file_type}/{date}/{file_name}"

    def _get_working_prefix(self, file_name: str) -> str:
        file_name = os.path.basename(file_name)
        return f"{S3_PREFIX}/{self.file_type}/{file_name}"

    def _remove_test_file_from_s3(self, file_name: str):
        s3 = S3Hook()
        archive_key = self._get_archive_prefix(file_name)
        working_key = self._get_working_prefix(file_name)
        s3.delete_objects(bucket=S3_BUCKET, keys=archive_key)
        s3.delete_objects(bucket=S3_BUCKET, keys=working_key)

    def _upload_test_data_to_s3(self, file_name: str):
        _, tail = os.path.split(file_name)
        destination = S3Location(
            bucket=S3_BUCKET,
            key=f"{S3_PREFIX}/{self.file_type}/{tail}",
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

    def _get_full_name_of_source_table(self, table_name: str) -> str:
        return table_name.format(database_name=SOURCE_DATABASE)

    def _get_full_name_of_target_table(self, table_name: str) -> str:
        return table_name.format(database_name=self.test_database_name)

    def _generate_test_table(self, table_name: str):
        target_table_name = self._get_full_name_of_target_table(table_name)
        source_table_name = self._get_full_name_of_source_table(table_name)
        create_table_sql = "CREATE TABLE IDENTIFIER(%(target)s) LIKE IDENTIFIER(%(source)s)"
        logger.info(f"Create test table: {target_table_name}")
        self.sonder_snowflake.execute(
            create_table_sql, {"target": target_table_name, "source": source_table_name}
        )

    def _generate_latest_data(self, latest_data: str):
        logger.info("Populate data to latest table")
        latest_table = self.config["tables"]["latest_table"]
        latest_table = self._get_full_name_of_target_table(latest_table)
        table = latest_table.split(".")
        df = pd.read_csv(latest_data)
        df.columns = df.columns.str.upper()
        # if "PARSED_AMENITY" in df.columns:
        #     df = df.drop("PARSED_AMENITY", 1)
        conn = self.sonder_snowflake.ctx
        pandas_tools.write_pandas(
            conn,
            df,
            database=table[0].upper(),
            schema=table[1].upper(),
            table_name=table[2].upper(),
            chunk_size=200,
        )
        self.sonder_snowflake.execute(
            "update IDENTIFIER(%(table)s) SET parsed_amenity=parse_json(parsed_amenity)",
            {"table": f"{self.test_database_name}.airdna.daily_properties_new_latest"},
        )

    def _generate_test_markets(self):
        logger.info("Create mock markets")
        target_table = self.config["tables"]["market_table"]
        target_table = self._get_full_name_of_target_table(target_table)
        for market in TEST_MARKETS:
            insert_row = (
                f"INSERT INTO {target_table} (FILE_TYPE, NAME) "
                f"SELECT '{self.market_type}', '{market}'"
            )
            self.sonder_snowflake.execute(insert_row)

    def _generate_test_database_and_schema(self):
        logger.info(f"creating database: {self.test_database_name}")
        params = {"database_name": self.test_database_name}
        self.environment_snowflake.execute(queries.create_db_sql, params)
        logger.info(
            f"Grant database {self.test_database_name} ownership to {AIRDNA_RUNNER_ROLE} role"
        )
        role_params = {"role_name": AIRDNA_RUNNER_ROLE, **params}
        self.environment_snowflake.execute(queries.grant_sql, role_params)
        logger.info("creating schema: AIRDNA and AIRDNA_MONITORING")
        self.sonder_snowflake.execute(queries.create_airdna_schema_sql)
        self.sonder_snowflake.execute(queries.create_airdna_monitoring_schema_sql)

    def create_test_db_environment(self):
        self._generate_test_database_and_schema()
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

    def drop_database(self):
        logger.info(f"Drop database: {self.test_database_name}")
        self.sonder_snowflake.execute(
            queries.drop_db_sql, {"database_name": self.test_database_name}
        )

    def prepare_test_environment(self):
        logger.info("Begin creating test environment")
        self.create_test_db_environment()
        self.upload_test_files_to_s3()

    def clean_up(self):
        logger.info("Begin tearing down test environment")
        self.drop_database()
        self.remove_test_files_from_s3()

    def validate_archive_logic(self):
        csv_files = self._get_list_csv_files_per_file_type()
        s3 = S3Hook()
        validate_s3_results = []
        for file_name in csv_files:
            key = self._get_archive_prefix(file_name)
            if not s3.check_for_key(key, bucket_name=S3_BUCKET):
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
        validate = DataValidation(self.sonder_snowflake, validate_config, self.test_database_name)
        data_validate_result = validate.validate()
        s3_validate_result = self.validate_archive_logic()
        validate_result = data_validate_result + s3_validate_result
        display_validation_results(validate_result)
        error = 0
        for result in validate_result:
            if result.outcome == ValidationOutcome.ERROR:
                error += 1
        return error

    def execute_py_file(self, branch: str, data_name: str):
        completed_process = subprocess.run(
            [
                "python",
                "python/data_acquisition/airdna/raw_data_ingestion.py",
                f"--branch={branch}",
                f"--data_name={data_name}",
                f"--script-to-run={self.python_filename}",
                f"--bucket={S3_BUCKET}",
                f"--database={self.test_database_name}",
                f"--role={AIRDNA_RUNNER_ROLE}",
                f"--warehouse={WAREHOUSE}",
            ]
        )
        completed_process.check_returncode()

    def run(self, branch: str, data_name: str):
        exit_code = 0
        last_exception = None
        try:
            self.prepare_test_environment()
            self.execute_py_file(branch, data_name)
            exit_code = self.validate()
        except Exception as e:
            logger.error(str(e))
            last_exception = e
        finally:
            self.clean_up()
            if last_exception:
                raise last_exception
            sys.exit(exit_code)
