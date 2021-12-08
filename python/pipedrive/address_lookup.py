import click
import os
import warnings
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from snowflake.connector import DictCursor
from typing import Any, Dict, Iterator

from python.pipedrive import queries
from python.pipedrive.geocode import GoogleGeocoder, GoogleGeocodeResult

DATABASE_NAME_BY_ENVIRONMENT = {
    "production": "SALESFORCE_MIGRATION",
    "staging": "SALESFORCE_MIGRATION_STAGE",
    "development": "SALESFORCE_MIGRATION_DEV",
}
VALID_ENVIRONMENT_NAMES = list(DATABASE_NAME_BY_ENVIRONMENT.keys())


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
    for row in cursor:
        yield {key.lower(): value for (key, value) in row.items()}


@click.group()
def entrypoint():
    pass


def resolve_full_table_name(environment: str):
    database = DATABASE_NAME_BY_ENVIRONMENT[environment]
    return f"{database}.PIPEDRIVE_UTILS.PERSON_ADDRESS_LOOKUP"


@entrypoint.command(
    name="create", help="Create the `person_address_lookup` table if it doesn't already exist"
)
@click.option(
    "--environment",
    type=click.Choice(VALID_ENVIRONMENT_NAMES),
    required=True,
    help=f"The target environment/database. One of {VALID_ENVIRONMENT_NAMES}",
)
def create_address_lookup_table(environment: str):
    sonder_snowflake = get_sonder_snowflake_connection()
    full_table_name = resolve_full_table_name(environment=environment)
    sonder_snowflake.execute(queries.CREATE_PERSON_ADDRESS_LOOKUP_TABLE_SQL, full_table_name)


def construct_person_address_information_from_location(
    person_id: int, geocode_result: GoogleGeocodeResult
) -> Dict[str, Any]:
    person_address_information = {
        "person_id": person_id,
        "full_address": geocode_result.formatted_address,
        "parsed_address": geocode_result.as_json(),
        "premise": geocode_result.premise,
        "building_number": geocode_result.building_number,
        "street": geocode_result.street,
        "city": geocode_result.city,
        "state": geocode_result.state,
        "country": geocode_result.country,
        "postal_code": geocode_result.postal_code,
    }
    return person_address_information


def insert_address_into_lookup_table(
    person_id: int, geocode_result: GoogleGeocodeResult, environment: str
) -> None:
    person_address_information = construct_person_address_information_from_location(
        person_id, geocode_result
    )

    sonder_snowflake = get_sonder_snowflake_connection()

    full_table_name = resolve_full_table_name(environment=environment)
    params = {"table": full_table_name, **person_address_information}
    sonder_snowflake.execute(queries.INSERT_ONE_ADDRESS_INTO_LOOKUP_TABLE_SQL, params)


@entrypoint.command(
    name="update", help="Update person_address_lookup table to include missing addresses"
)
@click.option(
    "--environment",
    type=click.Choice(VALID_ENVIRONMENT_NAMES),
    required=True,
    help=f"The target environment/database. One of {VALID_ENVIRONMENT_NAMES}",
)
def update_address_lookup_table(environment: str):
    geocoder = GoogleGeocoder(
        api_key=os.environ["PIPEDRIVE_TO_SALESFORCE_MIGRATION_GEOCODING_API_KEY"]
    )

    for person in pipedrive_person_objects_needing_address_parsing(environment):
        logger.info(f"Geocoding person object (ID={person['person_id']})")
        try:
            geocode_result = geocoder.geocode(person["full_address"])
        except Exception as exc:
            warnings.warn(
                f"Error when geocoding person "
                f"(ID={person['person_id']}, address='{person['full_address']}):"
                f"{str(exc)}"
            )
        else:
            insert_address_into_lookup_table(
                person["person_id"], geocode_result, environment=environment
            )


if __name__ == "__main__":
    entrypoint()
