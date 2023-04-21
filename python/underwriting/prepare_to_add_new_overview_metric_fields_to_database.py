"""
This script is used to get the SQL to add new fields to the underwriting model
overview metrics table.

It will compare the fields in the overview_metric_configs.yml file to the current table
in Snowflake.

Example usage:
python python/underwriting/prepare_to_add_new_overview_metric_fields_to_database.py \
        --environment=staging
"""

import click
import yaml
from pathlib import Path
from typing import List

from python.iadb import utils
from python.underwriting.underwriting_data_types.overview_metric_configs import (
    Field,
    OverviewMetricConfigurations,
)

DATABASE_FOR_ENVIRONMENT = {"prod": "DWH", "staging": "DWH_STAGE", "development": "DWH_DEV"}
DATABASE_DATA_TYPE = {
    "integer": "NUMBER(38, 0)",
    "float": "FLOAT",
    "text": "VARCHAR",
    "url": "VARCHAR",
    "date": "DATE",
    "datetime": "TIMESTAMP",
    "boolean": "BOOLEAN",
}


def load_overview_metric_configs() -> OverviewMetricConfigurations:
    config_yaml_file = (
        Path(__file__).parent / "underwriting_data_types" / "overview_metric_configs.yml"
    )
    with open(config_yaml_file, "r") as ff:
        contents = yaml.safe_load(ff)
    configurations = OverviewMetricConfigurations(**contents["configurations"])
    return configurations


def get_full_table_name(environment: str) -> str:
    database = DATABASE_FOR_ENVIRONMENT[environment]
    return f"{database}.ia_forecasting.underwriting_model_overview_metrics"


def get_database_column_names(environment: str) -> List[str]:
    database = DATABASE_FOR_ENVIRONMENT[environment]
    full_table_name = get_full_table_name(environment)

    sonder_snowflake = utils.get_sonder_snowflake_connection(database=database)

    query = "DESCRIBE TABLE IDENTIFIER(%s)"
    results = sonder_snowflake.ret_query(query, params=(full_table_name,), column_name_tolower=True)

    column_names = [row["name"].lower() for row in results]
    return column_names


def get_alter_table_statements(environment: str, fields_to_add: List[Field]) -> List[str]:
    alter_statements = []

    table = get_full_table_name(environment)
    for field in fields_to_add:
        data_type = DATABASE_DATA_TYPE[field.type]
        statement = f"ALTER TABLE {table} ADD COLUMN {field.database_column_name} {data_type};"
        alter_statements.append(statement)
    return alter_statements


def get_fields_to_add_to_database(*, desired: List[Field], reference: List[str]) -> List[Field]:
    to_add = [
        field
        for field in desired
        if field.database_column_name is not None
        and field.database_column_name.lower() not in reference
    ]
    return to_add


def print_alter_table_statements(alter_table_statements: List[str]) -> None:
    for statement in alter_table_statements:
        print(statement)


@click.command()
@click.option(
    "--environment",
    default="development",
    type=click.Choice(sorted(DATABASE_FOR_ENVIRONMENT.keys())),
)
def main(environment: str):
    configuration = load_overview_metric_configs()
    database_column_names = get_database_column_names(environment)

    fields_to_add = get_fields_to_add_to_database(
        desired=configuration.fields, reference=database_column_names
    )

    alter_table_statements = get_alter_table_statements(environment, fields_to_add)
    print_alter_table_statements(alter_table_statements)


if __name__ == "__main__":
    main()
