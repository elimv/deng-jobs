import click
import functools
import uuid

from airdna.python.data_acquisition.airdna.airdna_end_to_end_test import AirDNAEndToEndTest

TEST_DATABASE_PREFIX = "airdna_testing_"


@functools.lru_cache()
def get_test_database_name() -> str:
    return TEST_DATABASE_PREFIX + str(uuid.uuid4()).replace("-", "")


daily_property_config = {
    "tables": {
        "main_table": "{database_name}.AIRDNA.daily_properties_new",
        "latest_table": "{database_name}.AIRDNA.daily_properties_new_latest",
        "data_job_history_table": "{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": "{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "table_name": "daily_properties_new",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 9880,
        },
        {
            "name": "Validate total rows count in latest table",
            "table_name": "daily_properties_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 9881,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "table_name": "daily_properties_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-4958963-fake-id' AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-21934896"
            " where number of review is changed from 70 to 74",
            "table_name": "daily_properties_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-21934896' AND number_of_reviews=74"
            " AND snapshot_date='2022-04-18'",
            "expected": 1,
        },
    ],
}

daily_calendar_config = {
    "tables": {
        "main_table": "{database_name}.AIRDNA.daily_calendars_new",
        "latest_table": "{database_name}.AIRDNA.daily_calendars_new_latest",
        "data_job_history_table": "{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": "{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "table_name": "daily_calendars_new",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 70,
        },
        {
            "name": "Validate total rows count in latest table",
            "table_name": "daily_calendars_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 71,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "table_name": "daily_calendars_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-10075769-fake-id' AND"
            " target_date='2022-04-26' AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-10075769 "
            "and target_date 2022-04-26 where PRICE_USD is changed from 50 to 52 ",
            "table_name": "daily_calendars_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-10075769' AND target_date='2022-04-26'"
            " AND PRICE_USD=52 AND snapshot_date='2022-04-18'",
            "expected": 1,
        },
    ],
}

monthly_extended_config = {
    "tables": {
        "main_table": "{database_name}.AIRDNA.extended_properties",
        "latest_table": "{database_name}.AIRDNA.extended_properties_latest",
        "data_job_history_table": "{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": "{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "table_name": "extended_properties",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 4,
        },
        {
            "name": "Validate total rows count in latest table "
            "which is all new data + 1 fake property",
            "table_name": "extended_properties_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 5,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "table_name": "extended_properties_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-41168-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-41168"
            " where MAX_GUESTS is changed from 2 to 3 ",
            "table_name": "extended_properties_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-41168' AND MAX_GUESTS=3 AND snapshot_date='2022-03-17'",
            "expected": 1,
        },
    ],
}

monthly_performance_config = {
    "tables": {
        "main_table": "{database_name}.AIRDNA.monthly_performance_new",
        "latest_table": "{database_name}.AIRDNA.monthly_performance_new_latest",
        "data_job_history_table": "{database_name}.AIRDNA_MONITORING.data_job_history",
        "market_table": "{database_name}.AIRDNA_MONITORING.markets",
    },
    "validations": [
        {
            "name": "Validate total rows count in main table",
            "table_name": "monthly_performance_new",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 2055,
        },
        {
            "name": "Validate total rows count in latest table"
            " which is all new data + 1 fake property",
            "table_name": "monthly_performance_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)",
            "expected": 2056,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "table_name": "monthly_performance_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-13752769-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-13752769"
            " where OCCUPANCY_RATE is changed from 2 to 0",
            "table_name": "monthly_performance_new_latest",
            "schema": "airdna",
            "sql": "SELECT COUNT(*) as cnt FROM IDENTIFIER(%(target)s)"
            " WHERE property_id='ab-13752769' AND OCCUPANCY_RATE=0 AND snapshot_date='2022-03-17'",
            "expected": 1,
        },
    ],
}


def daily_property_test(database_name: str, branch: str):
    daily = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="daily_properties_new",
        market_type="daily_properties",
        config=daily_property_config,
        python_filename="daily_properties_import.py",
    )
    daily.run(branch, "daily_properties_new")


def daily_calendar_test(database_name: str, branch: str):
    calendar = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="daily_calendars_new",
        market_type="calendar_snapshots",
        config=daily_calendar_config,
        python_filename="daily_calendars_import.py",
    )
    calendar.run(branch, "daily_calendars_new")


def monthly_extended_test(database_name: str, branch: str):
    monthly_extended = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="monthly_extended_properties",
        market_type="monthly_extended_properties",
        config=monthly_extended_config,
        python_filename="monthly_extended_properties_import.py",
    )
    monthly_extended.run(branch, "monthly_extended_properties")


def monthly_performance_test(database_name: str, branch: str):
    monthly_performance = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="monthly_performance",
        market_type="monthly_performance",
        config=monthly_performance_config,
        python_filename="monthly_performance_import.py",
    )
    monthly_performance.run(branch, "monthly_performance")


JOB_TESTER_FUNCTIONS = {
    "daily_property": daily_property_test,
    "daily_calendar": daily_calendar_test,
    "monthly_extended": monthly_extended_test,
    "monthly_performance": monthly_performance_test,
}


@click.command("Command to run AirDNA data ingestion from end to end in dev environment")
@click.argument(
    "job_name",
    type=click.Choice(sorted(JOB_TESTER_FUNCTIONS.keys())),
)
@click.argument("branch", type=str)
def test(job_name: str, branch: str):
    job = JOB_TESTER_FUNCTIONS[job_name]
    database_name = get_test_database_name()
    job(database_name, branch)


if __name__ == "__main__":
    test()
