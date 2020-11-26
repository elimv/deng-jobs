from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util
from datetime import datetime
from dengbase.aws.aws_hook import AwsHook
import os

LOG = Util.get_logger(__name__)


DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'])

CREATE_DATABASE_SQL = "CREATE OR REPLACE DATABASE {} "
CLONE_SCHEMA_SQL = "CREATE OR REPLACE SCHEMA {} CLONE {} "
DATABASE_SHOW_GRANT_SQL = "SHOW GRANTS ON DATABASE {} " 
SCHEMA_SHOW_GRANT_SQL = "SHOW GRANTS ON SCHEMA {}.{}" 
GRANT_FUTURE_TABLE_SQL = "GRANT SELECT ON FUTURE TABLES IN SCHEMA {}.{} TO ROLE {};"
LOAD_GRANT_SQL = '''SELECT "privilege", "granted_on", "name", "granted_to", "grant_option", "grantee_name" FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
    '''



GRANT_SQL = "GRANT {} ON {} TO {}"
REVOKE_GRANT_SQL = "REVOKE ALL PRIVILEGES ON {} FROM {}"
    

execution_date = datetime.now().strftime("%Y-%m-%d")
execution_timestamp = datetime.now()
stage_db = str(os.getenv('PROD_REPL_STAGE_DB'))
prod_db = str(os.getenv('PROD_REPL_DB'))
future_grant_role = str(os.getenv('FUTURE_GRANT_ROLE'))
#stage_db = 'PROD_REPL_STAGE'
#prod_db = 'PROD_REPL_DEV'

def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output

def _create_database_operations(database):
    database_name = stage_db
    LOG.info("Working on database creation " + database_name)

    create_database_sql = CREATE_DATABASE_SQL.format(database_name)
    LOG.info("Executing... %s", create_database_sql)
    DWH.execute(create_database_sql)
    LOG.info("Database creation completed  " + database_name)

def _database_grant_operations(database):
    source_database_name = prod_db
    target_database_name = stage_db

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
        grant_sql = "GRANT "+eachrow['privilege']+" on "+ eachrow['granted_on']+ " "+ target_database_name + " to "+eachrow['granted_to']+" "+eachrow['grantee_name']+";"
        LOG.info("Executing... %s", grant_sql)
        DWH.execute(grant_sql)
        LOG.info("Execution completed... %s", grant_sql)

def _schema_clone_operations(schema):
    primary_schema_name = schema
    clone_schema_name = schema
    primary_schema = prod_db + "." + primary_schema_name
    clone_schema = stage_db + "." + clone_schema_name 
    final_schema = stage_db + "." + clone_schema_name
    LOG.info("Working on " + final_schema)


    clone_schema_sql = CLONE_SCHEMA_SQL.format(clone_schema,primary_schema)
    LOG.info("Executing... %s", clone_schema_sql)
    DWH.execute(clone_schema_sql)
    LOG.info("Cloned staging schema " + clone_schema + " from " + primary_schema)


def _schema_grant_revoke_operations(target_database,schema):
    target_database_name = target_database
    schema_name = schema


    # this section will run show grants on target schema to revoke all privileges
    schema_show_grant_sql = SCHEMA_SHOW_GRANT_SQL.format(target_database_name,schema_name)
    LOG.info("Executing... %s", schema_show_grant_sql)
    res = DWH.execute(schema_show_grant_sql)
    
    # this section will load all the grants in target schema in list 
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing schema... %s", load_grant_sql)
    res = DWH.ret_query(load_grant_sql)
    # This section will revoke all privileges on schema from different roles
    for eachrow in res:
        revoke_sql = "REVOKE ALL PRIVILEGES ON "+ eachrow['granted_on']+ " "+ target_database_name + "." + schema_name  + " FROM "+eachrow['granted_to']+" "+eachrow['grantee_name']+";"
        LOG.info("Executing... %s", revoke_sql)
        DWH.execute(revoke_sql)
        LOG.info("Revoke grants completed for.." + schema_name )

def _schema_grant_operations(source_database,target_database,schema):
    source_database_name = source_database
    target_database_name = target_database
    schema_name = schema


    # this section will run show grants on target schema to revoke all privileges
    schema_show_grant_sql = SCHEMA_SHOW_GRANT_SQL.format(source_database_name,schema_name)
    LOG.info("Executing... %s", schema_show_grant_sql)
    res = DWH.execute(schema_show_grant_sql)
    
    # this section will load all the grants in target schema in list 
    load_grant_sql = LOAD_GRANT_SQL
    LOG.info("Executing schema... %s", load_grant_sql)
    res = DWH.ret_query(load_grant_sql)
    # This section will revoke all privileges on schema from different roles
 
    for eachrow in res:
        if eachrow['privilege'].upper() == "OWNERSHIP":
            grant_sql = "GRANT "+eachrow['privilege']+" on "+ eachrow['granted_on']+ " "+ target_database_name + "." + schema_name  + " to "+eachrow['granted_to']+" "+eachrow['grantee_name']+";"
            LOG.info("Executing... %s", grant_sql)
            DWH.execute(grant_sql)
            LOG.info("Grants completed for.." + schema_name )

    # this section will grants different grants from source schemas to cloned schemas except ownership role   

    for eachrow in res:
        if eachrow['privilege'] != "OWNERSHIP":
            grant_sql = "GRANT "+eachrow['privilege']+" on "+ eachrow['granted_on']+ " "+ target_database_name + "." + schema_name  + " to "+eachrow['granted_to']+" "+eachrow['grantee_name']+";"
            LOG.info("Executing... %s", grant_sql)
            DWH.execute(grant_sql)
            LOG.info("Grants completed for.." + schema_name )

def _future_table_grant_operations(target_database,schema,role):
    target_database_name = target_database
    schema_name = schema
    role_name = role

    # this section will grant select to role on future table in the schemas
    grant_future_table_sql = GRANT_FUTURE_TABLE_SQL.format(target_database_name,schema_name,role_name)
    LOG.info("Executing... %s", grant_future_table_sql)
    res = DWH.execute(grant_future_table_sql)


schema_names = [
    {
        'schema_name': 'CORE_DATA_MODELS'
    },
    {
        'schema_name': 'CORE_DATA_MODELS_STAGING'
    },
    {
        'schema_name': 'CDM_SNAPSHOTS'
    },
    {
        'schema_name': 'CDM_SNAPSHOTS_STAGING'
    },
    {
        'schema_name': 'DASHBOARDS'
    },
    {
        'schema_name': 'FLATBOOK'
    },
    {
        'schema_name': 'FLATBOOK_PUBLIC'
    },
    {
        'schema_name': 'NETSUITE'
    },
    {
        'schema_name': 'NETSUITE_PUBLIC'
    },
    {
        'schema_name': 'NETSUITE_MODELED'
    },
    {
        'schema_name': 'UTILS'
    }
]



def main():

    LOG.info("Starting... PROD_REPL_STAGE database creation... " + str(execution_timestamp))
#    for database in clone_names:
    target_database_nm = stage_db
    source_database_nm = prod_db
    _create_database_operations(database=target_database_nm)
    _database_grant_operations(database=source_database_nm)

    # this section will clone the schemas given in the list of schema_names above
    
    LOG.info("Starting... PROD_REPL_STAGE schema cloning process... " + str(execution_timestamp))
    for schema in schema_names:
        target_database_nm = stage_db
        source_database_nm = prod_db
        role_nm = future_grant_role
        schema_nm = schema['schema_name']
        _schema_clone_operations(schema = schema_nm)
        _schema_grant_revoke_operations(target_database = target_database_nm,
                                        schema = schema_nm)
        _schema_grant_operations(source_database = source_database_nm,
                                 target_database = target_database_nm,
                                        schema = schema_nm)
        _future_table_grant_operations(target_database = target_database_nm,
                                        schema = schema_nm,
                                        role = role_nm)

    LOG.info("All Done ;-)")


if __name__ == '__main__':
    main()
