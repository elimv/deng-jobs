import os
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

LOG = Util.get_logger(__name__)


DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    role=snowflake_default_config.role,
    warehouse=snowflake_default_config.warehouse,
    account=snowflake_default_config.account,
    database=snowflake_default_config.database,
    schema=snowflake_default_config.schema,
)

CLONE_SCHEMA_SQL = "CREATE OR REPLACE SCHEMA {} CLONE {} "
SCHEMA_SHOW_GRANT_SQL = "SHOW GRANTS ON SCHEMA {}.{}"
GRANT_FUTURE_TABLE_SQL = "GRANT SELECT ON FUTURE TABLES IN SCHEMA {}.{} TO ROLE {};"
LOAD_GRANT_SQL = """SELECT "privilege", "granted_on", "name", "granted_to", "grant_option", "grantee_name" FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
    """


GRANT_SQL = "GRANT {} ON {} TO {}"
REVOKE_GRANT_SQL = "REVOKE ALL PRIVILEGES ON {} FROM {}"

EXECUTION_TIMESTAMP = datetime.now()
STAGE_DB = str(os.environ["PROD_REPL_STAGE_DB"])
PROD_DB = str(os.environ["PROD_REPL_DB"])


def _schema_clone_operations(schema_name: str):

    primary_schema = PROD_DB + "." + schema_name
    clone_schema = STAGE_DB + "." + schema_name
    final_schema = STAGE_DB + "." + schema_name
    LOG.info("Working on " + final_schema)

    clone_schema_sql = CLONE_SCHEMA_SQL.format(clone_schema, primary_schema)
    LOG.info("Executing... %s", clone_schema_sql)
    DWH.execute(clone_schema_sql)
    LOG.info("Cloned staging schema " + clone_schema + " from " + primary_schema)


def _schema_grant_revoke_operations(target_database_name: str, schema_name: str):

    # this section will run show grants on target schema to revoke all privileges
    schema_show_grant_sql = SCHEMA_SHOW_GRANT_SQL.format(target_database_name, schema_name)
    LOG.info("Executing... %s", schema_show_grant_sql)
    res = DWH.execute(schema_show_grant_sql)

    # this section will load all the grants in target schema in list
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing schema... %s", load_grant_sql)
    res = DWH.ret_query(load_grant_sql)
    # This section will revoke all privileges on schema from different roles
    for eachrow in res:
        revoke_sql = (
            "REVOKE ALL PRIVILEGES ON "
            + eachrow["granted_on"]
            + " "
            + target_database_name
            + "."
            + schema_name
            + " FROM "
            + eachrow["granted_to"]
            + " "
            + eachrow["grantee_name"]
            + ";"
        )
        LOG.info("Executing... %s", revoke_sql)
        DWH.execute(revoke_sql)
        LOG.info("Revoke grants completed for.." + schema_name)


def _schema_grant_operations(
    source_database_name: str, target_database_name: str, schema_name: str
):

    # this section will run show grants on target schema to revoke all privileges
    schema_show_grant_sql = SCHEMA_SHOW_GRANT_SQL.format(source_database_name, schema_name)
    LOG.info("Executing... %s", schema_show_grant_sql)
    res = DWH.execute(schema_show_grant_sql)

    # this section will load all the grants in target schema in list
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing schema... %s", load_grant_sql)
    res = DWH.ret_query(load_grant_sql)
    # This section will revoke all privileges on schema from different roles

    for eachrow in res:
        if eachrow["privilege"].upper() == "OWNERSHIP":
            grant_sql = (
                "GRANT "
                + eachrow["privilege"]
                + " on "
                + eachrow["granted_on"]
                + " "
                + target_database_name
                + "."
                + schema_name
                + " to "
                + eachrow["granted_to"]
                + " "
                + eachrow["grantee_name"]
                + ";"
            )
            LOG.info("Executing... %s", grant_sql)
            DWH.execute(grant_sql)
            LOG.info("Grants completed for.." + schema_name)

    # this section will grants different grants from source schemas to cloned schemas except ownership role

    for eachrow in res:
        if eachrow["privilege"] != "OWNERSHIP":
            grant_sql = (
                "GRANT "
                + eachrow["privilege"]
                + " on "
                + eachrow["granted_on"]
                + " "
                + target_database_name
                + "."
                + schema_name
                + " to "
                + eachrow["granted_to"]
                + " "
                + eachrow["grantee_name"]
                + ";"
            )
            LOG.info("Executing... %s", grant_sql)
            DWH.execute(grant_sql)
            LOG.info("Grants completed for.." + schema_name)


schema_names = [
    {"schema_name": "CORE_DATA_MODELS"},
    {"schema_name": "CORE_DATA_MODELS_STAGING"},
    {"schema_name": "CDM_SNAPSHOTS"},
    {"schema_name": "CDM_SNAPSHOTS_STAGING"},
    {"schema_name": "DASHBOARDS"},
    {"schema_name": "DASHBOARDS_STAGING"},
    {"schema_name": "FLATBOOK"},
    {"schema_name": "FLATBOOK_PUBLIC"},
    {"schema_name": "NETSUITE"},
    {"schema_name": "NETSUITE_PUBLIC"},
    {"schema_name": "NETSUITE_MODELED"},
    {"schema_name": "BACKBONE_PUBLIC"},
    {"schema_name": "OTAUTOMATE_PUBLIC"},
    {"schema_name": "UTILS"},
]


def main():

    # this section will clone the schemas given in the list of schema_names above

    LOG.info("Starting... PROD_REPL_STAGE schema cloning process... " + str(EXECUTION_TIMESTAMP))
    for schema in schema_names:
        schema_nm = schema["schema_name"]
        _schema_clone_operations(schema_name=schema_nm)
        _schema_grant_revoke_operations(STAGE_DB, schema_name=schema_nm)
        _schema_grant_operations(PROD_DB, STAGE_DB, schema_name=schema_nm)

    LOG.info("All Done ;-)")


if __name__ == "__main__":
    main()
