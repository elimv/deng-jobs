import os
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from textwrap import dedent
from typing import Any, List

from python.snowflake_default_config import get_snowflake_default_config

LOG = Util.get_logger(__name__)


CLONE_SCHEMA_SQL = "CREATE OR REPLACE SCHEMA {} CLONE {} "
SCHEMA_SHOW_GRANT_SQL = "SHOW GRANTS ON SCHEMA {}.{}"
SCHEMA_SHOW_FUTURE_GRANT_SQL = "SHOW FUTURE GRANTS IN SCHEMA {}.{}"
LOAD_GRANT_SQL = """
    SELECT "privilege", "granted_on", "name", "granted_to", "grant_option", "grantee_name"
    FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
    """
LOAD_FUTURE_GRANT_SQL = """
    SELECT "privilege", "grant_on", "name", "grant_to", "grant_option", "grantee_name"
    FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
    """

EXECUTION_TIMESTAMP = datetime.now()


def validate_sources():
    pass


def inspect_grants(
    snowflake: SonderSnowflake, show_grant_sql: str, load_grant_sql: str
) -> List[Any]:
    # this section will run show grants on target schema to revoke all privileges
    LOG.info("Executing... %s", show_grant_sql)
    snowflake.execute(show_grant_sql)

    # this section will load all the grants in target schema in list
    load_grant_sql = load_grant_sql
    LOG.info("Executing schema... %s", load_grant_sql)
    grants = snowflake.ret_query(load_grant_sql)
    grants = filter_grants(grants)
    return grants


def filter_grants(grants: List[dict]) -> List[dict]:
    """
    Snowflake has a syntax inconsistency in showing ML class grants versus actually
    granting them, thus breaking this entire script. Rather than add special handling
    for those grants.
    This method removes them. Also, some grants have changed in functionality.
    https://docs.snowflake.com/en/sql-reference/sql/grant-privilege
    https://tinyurl.com/4cwu5h6e
    """
    BROKEN_GRANT_KEYWORDS = ["FORECAST", "ANOMALY_DETECTION", "REFERENCE_USAGE"]
    filtered_grants = []
    for grant in grants:
        if any([keyword in grant["privilege"] for keyword in BROKEN_GRANT_KEYWORDS]):
            continue
        else:
            filtered_grants.append(grant)
    return filtered_grants


def clone_operations(snowflake: SonderSnowflake, clone_sql: str) -> None:

    LOG.info(f"Executing... {clone_sql}")
    snowflake.execute(clone_sql)
    LOG.info(f"Cloned staging schema {clone_sql}")


def grant_revoke_operations(
    snowflake: SonderSnowflake, target_database_name: str, schema_name: str
) -> None:

    # this section will run show grants on target schema to revoke all privileges
    schema_show_grant_sql = SCHEMA_SHOW_GRANT_SQL.format(target_database_name, schema_name)
    LOG.info("Executing... %s", schema_show_grant_sql)
    grants = snowflake.execute(schema_show_grant_sql)

    # this section will load all the grants in target schema in list
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing schema... %s", load_grant_sql)
    grants = snowflake.ret_query(load_grant_sql)
    # This section will revoke all privileges on schema from different roles
    for grant in grants:
        if grant["privilege"].upper() != "OWNERSHIP":
            revoke_sql = f"""REVOKE {grant['privilege']} ON {grant['granted_on']}
                        {target_database_name}.{schema_name}
                    FROM {grant['granted_to']} {grant['grantee_name']}
                """
            LOG.info("Executing... %s", dedent(revoke_sql))
            snowflake.execute(revoke_sql)


def grant_operations_on_schema(
    snowflake: SonderSnowflake,
    grants: List[Any],
    target_database_name: str,
    schema_name: str = None,
) -> None:

    for grant in grants:
        if grant["privilege"].upper() != "OWNERSHIP":
            grant_sql = f"""
                GRANT {grant['privilege']} ON {grant['granted_on']}
                    {target_database_name}.{schema_name}
                TO {grant['granted_to']} {grant['grantee_name']}
            """
            LOG.info("Executing... %s", grant_sql)
            snowflake.execute(grant_sql)


def grant_operations_on_database(
    snowflake: SonderSnowflake, grants: List[Any], target_database_name: str
) -> None:

    for grant in grants:
        if grant["privilege"].upper() != "OWNERSHIP":
            grant_sql = f"""
                GRANT {grant['privilege']} ON {grant['granted_on']}
                    {target_database_name}
                TO {grant['granted_to']} {grant['grantee_name']}
            """
            LOG.info("Executing... %s", grant_sql)
            snowflake.execute(grant_sql)


def grant_future_operations_on_schema(
    snowflake: SonderSnowflake,
    grants: List[Any],
    target_database_name: str,
    schema_name: str = None,
) -> None:

    for grant in grants:
        if grant["privilege"].upper() != "OWNERSHIP":
            if grant["grant_on"] == "EXTERNAL_TABLE":
                grant["grant_on"] = "EXTERNAL TABLE"

            grant_target_pluralized = f"{grant['grant_on']}S"

            grant_sql = f"""
                GRANT {grant['privilege']} ON FUTURE {grant_target_pluralized}
                IN SCHEMA {target_database_name}.{schema_name}
                TO {grant['grant_to']} {grant['grantee_name']}
            """
            LOG.info("Executing... %s", grant_sql)
            snowflake.execute(grant_sql)


def grant_future_operations_on_database(
    snowflake: SonderSnowflake, grants: List[Any], target_database_name: str
) -> None:

    for grant in grants:
        if grant["privilege"].upper() != "OWNERSHIP":
            if grant["grant_on"] == "EXTERNAL_TABLE":
                grant["grant_on"] = "EXTERNAL TABLE"

            grant_target_pluralized = f"{grant['grant_on']}S"

            grant_sql = f"""
                GRANT {grant['privilege']} ON FUTURE {grant_target_pluralized}
                IN DATABASE {target_database_name}
                TO {grant['grant_to']} {grant['grantee_name']}
            """
            LOG.info("Executing... %s", grant_sql)
            snowflake.execute(grant_sql)


def grant_ownership(
    snowflake: SonderSnowflake, source_db_name: str, cloned_db_name: str, schema_name: str
) -> None:

    sql = f"""
        SELECT schema_owner
        FROM {source_db_name}.information_schema.schemata
        WHERE schema_name = '{schema_name.upper()}'
    """
    rs = snowflake.ret_query(sql)
    schema_owner = rs[0]["SCHEMA_OWNER"]

    grant_owner_sql = (
        f"grant ownership on schema {cloned_db_name}.{schema_name} to role {schema_owner}"
    )
    snowflake.execute(grant_owner_sql)
    LOG.info(f"grant sql = {grant_owner_sql}")


def main():

    snowflake_default_config = get_snowflake_default_config()

    # this section will clone the schemas given in the list of schema_names above
    cloned_suffx = "_STAGE"

    schema_list = [
        "ANAPLAN",
        "CORE_DATA_MODELS",
        "CORE_DATA_MODELS_STAGING",
        "CDM_SNAPSHOTS",
        "CDM_SNAPSHOTS_STAGING",
        "DASHBOARDS",
        "DASHBOARDS_STAGING",
        "FLATBOOK",
        "FLATBOOK_PUBLIC",
        "NETSUITE",
        "NETSUITE_PUBLIC",
        "NETSUITE_MODELED",
        "BACKBONE_PUBLIC",
        "OTAUTOMATE_PUBLIC",
        "SALESFORCE",
        "UTILS",
    ]

    schema_names = [
        {
            "source_db": "PROD_REPL",
            "cloned_db": f"PROD_REPL{cloned_suffx}",
            "schema_name": schema_name,
        }
        for schema_name in schema_list
    ]

    database_names = [{"source_db": "DWH", "cloned_db": f"DWH{cloned_suffx}"}]

    snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role="SYSADMIN",
        warehouse=snowflake_default_config.warehouse,
        account=snowflake_default_config.account,
        database=snowflake_default_config.database,
        schema=snowflake_default_config.schema,
    )

    LOG.info("Starting cloning ... " + str(EXECUTION_TIMESTAMP))
    for schema in schema_names:
        clone_operations(
            snowflake,
            f"""
                CREATE OR REPLACE SCHEMA {schema['cloned_db']}.{schema['schema_name']}
                CLONE {schema['source_db']}.{schema['schema_name']}""",
        )

        grant_ownership(snowflake, schema["source_db"], schema["cloned_db"], schema["schema_name"])

        grants = inspect_grants(
            snowflake,
            SCHEMA_SHOW_GRANT_SQL.format(schema["source_db"], schema["schema_name"]),
            LOAD_GRANT_SQL,
        )
        grant_operations_on_schema(
            snowflake, grants, schema["cloned_db"], schema_name=schema["schema_name"]
        )

        grants = inspect_grants(
            snowflake,
            SCHEMA_SHOW_FUTURE_GRANT_SQL.format(
                schema["source_db"],
                schema["schema_name"],
            ),
            LOAD_FUTURE_GRANT_SQL,
        )
        grant_future_operations_on_schema(
            snowflake, grants, schema["cloned_db"], schema_name=schema["schema_name"]
        )

    for database in database_names:
        clone_operations(
            snowflake,
            f"CREATE OR REPLACE DATABASE {database['cloned_db']} CLONE {database['source_db']}",
        )
        grants = inspect_grants(
            snowflake, f"show grants on database {database['source_db']}", LOAD_GRANT_SQL
        )
        grant_operations_on_database(snowflake, grants, database["cloned_db"])

        grants = inspect_grants(
            snowflake,
            f"show future grants in database {database['source_db']}",
            LOAD_FUTURE_GRANT_SQL,
        )
        grant_future_operations_on_database(snowflake, grants, database["cloned_db"])

    LOG.info("All Done. ")

    snowflake.close()


if __name__ == "__main__":
    main()
