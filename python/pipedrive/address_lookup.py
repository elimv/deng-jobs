import click
import googlemaps
import os
import pprint
from dengbase.sonder_snowflake import SonderSnowflake
from snowflake.connector import DictCursor
from typing import Any, Dict, Iterator

from python.pipedrive import queries

DATABASE_NAME_BY_ENVIRONMENT = {
    "production": "SALESFORCE_MIGRATION",
    "staging": "SALESFORCE_MIGRATION_STAGE",
    "dev": "SALESFORCE_MIGRATION_DEV",
}


def get_sonder_snowflake_connection(role: str = "DATA", warehouse: str = "DATA") -> SonderSnowflake:
    """Return an active connection to the Sonder Snowflake database. The details of the connection
    are read from environment variables:
    - SNOWFLAKE_USER
    - SNOWFLAKE_PASSWORD
    - SNOWFLAKE_ACCOUNT

    :param role: The Snowflake role to use (Default: DATA)
    :param warehouse: The name of the warehouse to use (Default: DATA)
    :return: A SonderSnowflake object
    """
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=warehouse,
        role=role,
    )
    return sonder_snowflake


def pipedrive_person_objects_needing_address_parsing(environment: str) -> Iterator[Dict[str, Any]]:
    sonder_snowflake = get_sonder_snowflake_connection()
    cursor = sonder_snowflake.ctx.cursor(DictCursor)

    cursor.execute(
        queries.PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL,
        resolve_full_table_name(environment=environment),
    )
    yield from cursor


@click.group()
def entrypoint():
    pass


def resolve_full_table_name(environment: str):
    database = DATABASE_NAME_BY_ENVIRONMENT[environment]
    return f"{database}.PIPEDRIVE.PERSON_ADDRESS_LOOKUP"


@entrypoint.command(
    name="create", help="Create the `person_address_lookup` table if it doesn't already exist"
)
@click.option(
    "--environment",
    type=click.Choice(["production", "staging", "dev"]),
    required=True,
    help="The target environment/database: 'production', 'staging', or 'dev'",
)
def create_address_lookup_table(environment: str):
    sonder_snowflake = get_sonder_snowflake_connection()
    full_table_name = resolve_full_table_name(environment=environment)
    sonder_snowflake.execute(queries.CREATE_PERSON_ADDRESS_LOOKUP_TABLE_SQL, full_table_name)


@entrypoint.command(
    name="update", help="Update person_address_lookup table to include missing addresses"
)
@click.option(
    "--environment",
    type=click.Choice(["production", "staging", "dev"]),
    required=True,
    help="The target environment/database: 'production', 'staging', or 'dev'",
)
def update_address_lookup_table(environment: str):
    gmaps = googlemaps.Client(key=os.environ["GOOGLE_MAPS_GEOCODING_API_KEY"])
    for person in pipedrive_person_objects_needing_address_parsing(environment):
        if not person["full_address"]:
            continue
        print(person)
        location = gmaps.geocode(person["full_address"])
        pprint.pprint(location)


if __name__ == "__main__":
    entrypoint()
