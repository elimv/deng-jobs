import click
import os
import re
from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import datetime, timedelta
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.snowflake_default_config import get_snowflake_default_config

LOG = Util.get_logger(__name__)


def _get_snowflake(database_name: str):
    snowflake_default_config = get_snowflake_default_config()
    snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="data_etl",
        database=database_name,
        account=snowflake_default_config.account,
        role=snowflake_default_config.role,
        schema=snowflake_default_config.schema,
    )
    return snowflake


s3 = S3Hook()

WORKING_PREFIX = "airdna/working"
ARCHIVE_PREFIX = "airdna/archive/raw"
FAILED_PREFIX = "airdna/failed"

KEY_NAME = {
    "calendar_snapshots": "daily_calendars_new",
    "daily_properties": "daily_properties_new",
    "monthly_extended_properties": "monthly_extended_properties",
    "monthly_performance": "monthly_performance",
}

# for calendar_snapshots: files look like sonder_atlanta_forward_2020-09-20.csv
# for properties_snapshots: file names like sonder_atlanta_property_extended_2020-09-20.csv
# for extended properties: Canada-victoria_Property_Extended_Match_2020-09-24.csv
# for monthly_performance: Canada-victoria_Monthly_Match_2020-09-24.csv

# TODO: USE NAMED GROUPS (https://docs.python.org/3/library/re.html) AFTER FINALIZING THE FORMAT
#       WITH AIRDNA
FILE_PATTERN = {
    "calendar_snapshots": [("(.*)_(.*)_forward_(.*).csv", 2, 3)],
    "daily_properties": [("(.*)_(.*)_property_extended_(.*).csv", 2, 3)],
    "monthly_extended_properties": [
        ("([^-]*)-(.*)_Property_Extended_Match_(.*).csv", 2, 3),
        ("([^-]*)-(.*)_1Month_Property_Extended_Match_(.*).csv", 2, 3),
        ("(.*)_Property_Extended_Match_(.*).csv", 1, 2),
    ],
    "monthly_performance": [
        ("([^-]*)-(.*)_1Month_Monthly_Match_(.*).csv", 2, 3),
        ("([^-]*)-(.*)_Month_Monthly_Match_(.*).csv", 2, 3),
        ("([^-]*)-(.*)_Monthly_Match_(.*).csv", 2, 3),
        ("(.*)_Monthly_Match_(.*).csv", 1, 2),
    ],
}


class FileChecker(ABC):
    def __init__(self, file_type: str, date: datetime, s3_bucket: str, database: str):
        self.file_type = file_type
        self.s3_bucket = s3_bucket
        self.pattern = FILE_PATTERN[self.file_type]
        self.working_prefix = f"{WORKING_PREFIX}/{KEY_NAME[self.file_type]}"
        self.archive_prefix = f"{ARCHIVE_PREFIX}/{KEY_NAME[self.file_type]}"
        self.failed_prefix = f"{FAILED_PREFIX}/{KEY_NAME[self.file_type]}"
        self.snowflake = _get_snowflake(database)
        self.market_set = self.get_marketset(date)
        self.market_size = len(self.market_set)
        self.check_date = date
        self.check_date_str = self.check_date.strftime("%Y-%m-%d")
        self.archived_files_to_check = self.list_archive_files()
        self.failed_list = self.list_failed_files()
        LOG.info(f"Total # of archived {self.file_type} file = {len(self.archived_files_to_check)}")

    def check_file_name(self):

        file_list = s3.list_keys(bucket_name=self.s3_bucket, prefix=self.working_prefix)

        LOG.info(
            f"Number of {self.file_type} files to be ingested in {self.working_prefix}: "
            f"{len(file_list) - 1}"
        )

        all_errors = []
        for file_name in file_list:
            file_name = str(file_name)
            if file_name.endswith("csv"):
                try:
                    LOG.info(f"Checking file_name {file_name}")
                    market, report_date = self.get_market_and_report_date(file_name.split("/")[-1])
                    if market not in self.market_set:
                        raise ValueError(
                            f"{market} not in airdna_monitoring.markets "
                            f"but files have been received."
                        )
                except Exception as e:
                    all_errors.append(str(e))
            else:
                LOG.info(f"Skipping {file_name}")

        if all_errors:
            raise ValueError(";\n".join(all_errors))

    def check_missing_markets(self):

        LOG.info(f"Checking completeness for {self.file_type} of {self.check_date_str}")
        market_set = deepcopy(self.market_set)
        for file_name in self.archived_files_to_check:
            market, _ = self.get_market_and_report_date(file_name)
            try:
                market_set.remove(market)
            except KeyError:
                if market not in self.market_set:
                    raise ValueError(
                        f"{market} for {file_name} not in airdna_monitoring.markets "
                        f"but files have been received."
                    )

        # if file is missing in archive, it may be in "failed"
        if len(market_set) == 0:
            LOG.info(f"All markets imported for {self.file_type}: market size {self.market_size}")
            return
        else:
            failed_market = []
            for file_name in self.failed_list:
                market, report_date = self.get_market_and_report_date(file_name)
                if self.satisfy_check_date(report_date):
                    failed_market.append(market)
                    market_set.remove(market)
            if len(failed_market) > 0:
                LOG.info(
                    f"Following markets failed to import for {self.check_date_str}: {failed_market}"
                )
                raise ValueError(
                    f"Following markets failed to import for {self.check_date_str}: {failed_market}"
                )

        if len(market_set) != 0:
            LOG.info(f"Missing the following markets {market_set} for {self.file_type}")
            raise ValueError(f"Missing the following markets {market_set} for {self.file_type}")
        else:
            LOG.info(f"No missing markets for {self.file_type}")

    def get_marketset(self, date: datetime):
        date_str = date.strftime("%Y-%m-%d")
        sql_markets = (
            f"SELECT file_type, name FROM airdna_monitoring.markets "
            f"WHERE file_type = '{self.file_type}' and created_datetime_utc <= '{date_str}';"
        )
        ret = self.snowflake.ret_query(sql_markets)
        return {e["NAME"] for e in ret}

    def list_failed_files(self):
        keys = s3.list_keys(bucket_name=self.s3_bucket, prefix=self.failed_prefix)
        ret_data = []
        for file_name in keys:
            file_name = str(file_name)
            if file_name.endswith("csv"):
                ret_data.append(file_name)
        return ret_data

    def get_market_and_report_date(self, file_name: str):
        for pattern in self.pattern:
            match_pattern = pattern[0]
            group_number_market = pattern[1]
            group_number_report__date = pattern[2]
            res = re.search(match_pattern, file_name)
            if not res:
                raise ValueError(
                    f"Unable to match {file_name} against pattern of {self.pattern}. "
                    f"{file_name} is not properly formed. Inform AirDNA"
                )

            market = res.group(group_number_market).replace("-", "")
            report_date = res.group(group_number_report__date)
            # market cannot have '_' in it.
            if market.find("_") != -1:
                continue
            try:
                datetime.strptime(report_date, "%Y-%m-%d")
            except ValueError:
                raise ValueError(
                    f"{report_date} doesn't appear to be correctly formatted "
                    f"in file name {file_name}"
                )

            return market, report_date

    @abstractmethod
    def list_archive_files(self):
        pass

    @abstractmethod
    def satisfy_check_date(self, date):
        pass


class DailyFileCheck(FileChecker):
    def list_archive_files(self):
        today = datetime.utcnow()
        check_date_str = self.check_date.strftime("%Y-%m-%d")
        # Don't check the archived files for today since files may not be archived yet
        LOG.info(f"check date = {self.check_date} today = {today}")
        if self.check_date < today:
            file_list = s3.list_keys(
                bucket_name=self.s3_bucket, prefix=f"{self.archive_prefix}/{check_date_str}"
            )
            return [each_file.split("/")[-1] for each_file in file_list]
        return []

    def satisfy_check_date(self, date):
        return date == self.check_date_str


class MonthlyFileCheck(FileChecker):
    def list_archive_files(self):
        file_list = []
        prefix = s3.list_prefixes(
            bucket_name=self.s3_bucket, prefix=f"{self.archive_prefix}/", delimiter="/"
        )
        for p in prefix:
            # since we are listing prefixes, so p is guaranteed to contain self.archive_prefix
            date = p[len(self.archive_prefix) + 1 : -1]
            if self.satisfy_check_date(date):
                all_files = s3.list_keys(bucket_name=self.s3_bucket, prefix=p)
                file_list.extend([each_file.split("/")[-1] for each_file in all_files])

        return file_list

    def satisfy_check_date(self, date):
        first_day = self.check_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = first_day - timedelta(days=1)
        first_day = end.replace(day=1)
        first_str = first_day.strftime("%Y-%m-%d")
        end_str = end.strftime("%Y-%m-%d")
        return first_str <= date <= end_str


@click.option(
    "--check-type",
    type=click.Choice(["file_name", "missing_markets"], case_sensitive=False),
    help="Check type Should be either 'file_name' or 'missing_markets'",
    required=True,
)
@click.option(
    "--bucket",
    type=str,
    help="Specify s3 bucket name where the Airdna files are located at",
    required=True,
)
@click.option(
    "--database",
    type=str,
    help="Specify database name",
    required=True,
)
@click.command(help="Use jinja template to replace the variables")
def main(check_type, bucket, database):

    if not check_type:
        raise ValueError("Check type must be specified")

    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    daily_check = [
        DailyFileCheck("calendar_snapshots", yesterday, bucket, database),
        DailyFileCheck("daily_properties", yesterday, bucket, database),
    ]
    errors = []

    for d in daily_check:
        try:
            if check_type == "file_name":
                d.check_file_name()
            elif check_type == "missing_markets":
                d.check_missing_markets()
            else:
                raise ValueError(f"Unsupported check {check_type}")
        except Exception as e:
            errors.append(str(e))

    # We are not checking missing markets for monthly files for now
    # until we can get airdna to commit to file format
    # TODO: communicate with airdna to finalize the file format
    # monthly_check = [
    #     MonthlyFileCheck('monthly_extended_properties', now),
    #     MonthlyFileCheck('monthly_performance', now),
    # ]
    # for c in monthly_check:
    #     try:
    #         # c.check_file_name()
    #         # c.check_missing_markets()
    #     except Exception as e:
    #         errors.append(str(e))

    if len(errors) > 0:
        err_str = "\n".join(errors)
        LOG.error(err_str)
        raise ValueError(f"Error: {err_str}")


if __name__ == "__main__":
    main()
