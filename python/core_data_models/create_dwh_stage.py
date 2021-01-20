import os
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

LOG = Util.get_logger(__name__)


DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    role=os.environ["SYSADMIN_ROLE"],
)

CLONE_DATABASE_SQL = "CREATE OR REPLACE DATABASE {} CLONE {}"
DATABASE_SHOW_GRANT_SQL = "SHOW GRANTS ON DATABASE {} "
GRANT_FUTURE_TABLE_SQL = "GRANT SELECT ON FUTURE TABLES IN SCHEMA {}.{} TO ROLE {};"
LOAD_GRANT_SQL = """SELECT "privilege", "granted_on", "name", "granted_to", "grant_option", "grantee_name" FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
    """
REVOKE_GRANT_SQL = "REVOKE ALL PRIVILEGES ON WAREHOUSE {} FROM ROLE {}"


EXECUTION_TIMESTAMP = datetime.now()
STAGE_DB = str(os.environ["DWH_STAGE_DB"])
PROD_DB = str(os.environ["DWH_PROD_DB"])


def _clone_database_operations(target_database_name: str, source_database_name: str):
    LOG.info("Working on database cloning " + target_database_name)

    clone_database_sql = CLONE_DATABASE_SQL.format(target_database_name, source_database_name)
    LOG.info("Executing... %s", clone_database_sql)
    DWH.execute(clone_database_sql)
    LOG.info("Database cloning completed  " + target_database_name)


def _database_grant_operations(target_database_name: str, source_database_name: str):

    # this section will run show grants on source database
    LOG.info("Getting grant on source database " + source_database_name)
    database_show_grant_sql = DATABASE_SHOW_GRANT_SQL.format(source_database_name)
    LOG.info("Executing... %s", database_show_grant_sql)
    res = DWH.execute(database_show_grant_sql)

    # this section will load all the grants in source database in the res
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing... %s", load_grant_sql)
    res = DWH.ret_query(load_grant_sql)
    for eachrow in res:
        grant_sql = (
            "GRANT "
            + eachrow["privilege"]
            + " on "
            + eachrow["granted_on"]
            + " "
            + target_database_name
            + " to "
            + eachrow["granted_to"]
            + " "
            + eachrow["grantee_name"]
            + ";"
        )
        LOG.info("Executing... %s", grant_sql)
        DWH.execute(grant_sql)
        LOG.info("Execution completed... %s", grant_sql)


def main():

    # this section will clone the database

    LOG.info("Starting... DWH_STAGE database cloning process... " + str(EXECUTION_TIMESTAMP))
    _clone_database_operations(target_database_name=STAGE_DB, source_database_name=PROD_DB)
    _database_grant_operations(target_database_name=STAGE_DB, source_database_name=PROD_DB)

    LOG.info("All Done ;-)")


if __name__ == "__main__":
    main()
