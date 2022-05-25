import click

from python.data_acquisition.airdna.airdna_end_to_end_test import (
    AirDNAEndToEndTest,
    get_test_database_name,
)

database_name = get_test_database_name()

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
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_properties_new",
            "expected": 9876,
        },
        {
            "name": "Validate total rows count in latest table",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.daily_properties_new_latest",
            "expected": 9877,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_properties_new_latest"
            f" WHERE property_id='ab-4958963-fake-id' AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-21934896"
            " where number of review is changed from 70 to 74",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_properties_new_latest"
            f" WHERE property_id='ab-21934896' AND number_of_reviews=74"
            f" AND snapshot_date='2022-04-18'",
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
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_calendars_new",
            "expected": 70,
        },
        {
            "name": "Validate total rows count in latest table",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_calendars_new_latest",
            "expected": 71,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_calendars_new_latest"
            f" WHERE property_id='ab-10075769-fake-id' AND"
            f" target_date='2022-04-26' AND snapshot_date='2022-04-17'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-10075769 "
            "and target_date 2022-04-26 where PRICE_USD is changed from 50 to 52 ",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.daily_calendars_new_latest"
            f" WHERE property_id='ab-10075769' AND target_date='2022-04-26'"
            f" AND PRICE_USD=52 AND snapshot_date='2022-04-18'",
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
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.extended_properties",
            "expected": 1548,
        },
        {
            "name": "Validate total rows count in latest table "
            "which is all new data + 1 fake property",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.extended_properties_latest",
            "expected": 1549,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.extended_properties_latest"
            f" WHERE property_id='ab-41168-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-41168"
            " where MAX_GUESTS is changed from 2 to 3 ",
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.extended_properties_latest"
            f" WHERE property_id='ab-41168' AND MAX_GUESTS=3 AND snapshot_date='2022-03-17'",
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
            "sql": f"SELECT COUNT(*) as cnt FROM {database_name}.AIRDNA.monthly_performance_new",
            "expected": 2055,
        },
        {
            "name": "Validate total rows count in latest table"
            " which is all new data + 1 fake property",
            "sql": f"SELECT COUNT(*) as cnt FROM"
            f" {database_name}.AIRDNA.monthly_performance_new_latest",
            "expected": 2056,
        },
        {
            "name": "Validate total rows count in latest table of fake property_id",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new_latest"
            f" WHERE property_id='ab-13752769-fake-id' AND snapshot_date='2022-02-18'",
            "expected": 1,
        },
        {
            "name": "Validate total rows count in latest table of property_id ab-13752769"
            " where OCCUPANCY_RATE is changed from 2 to 0",
            "sql": f"SELECT COUNT(*) as cnt"
            f" FROM {database_name}.AIRDNA.monthly_performance_new_latest"
            f" WHERE property_id='ab-13752769' AND OCCUPANCY_RATE=0 AND snapshot_date='2022-03-17'",
            "expected": 1,
        },
    ],
}


def daily_property_test():
    daily = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="daily_properties_new",
        market_type="daily_properties",
        config=daily_property_config,
        python_filename="daily_properties_import.py",
    )
    daily.run()


def daily_calendar_test():
    calendar = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="daily_calendars_new",
        market_type="calendar_snapshots",
        config=daily_calendar_config,
        python_filename="daily_calendars_import.py",
    )
    calendar.run()


def monthly_extended_test():
    monthly_extended = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="monthly_extended_properties",
        market_type="monthly_extended_properties",
        config=monthly_extended_config,
        python_filename="monthly_extended_properties_import.py",
    )
    monthly_extended.run()


def monthly_performance_test():
    monthly_performance = AirDNAEndToEndTest(
        database_name=database_name,
        file_type="monthly_performance",
        market_type="monthly_performance",
        config=monthly_performance_config,
        python_filename="monthly_performance_import.py",
    )
    monthly_performance.run()


@click.command("Command to run AirDNA data ingestion from end to end in dev environment")
@click.argument(
    "job_name",
    type=click.Choice(
        [
            "daily_property_test",
            "daily_calendar_test",
            "monthly_extended_test",
            "monthly_performance_test",
        ]
    ),
)
def test(job_name: str):
    job = eval(job_name)
    job()


if __name__ == "__main__":
    test()
