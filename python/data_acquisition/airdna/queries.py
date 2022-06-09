create_db_sql = """
    CREATE TRANSIENT DATABASE IDENTIFIER(%(database_name)s)
    DATA_RETENTION_TIME_IN_DAYS = 1
    MAX_DATA_EXTENSION_TIME_IN_DAYS = 1
    comment = 'This database is used to test airdna';
"""
create_airdna_schema_sql = """
    CREATE TRANSIENT SCHEMA airdna
    DATA_RETENTION_TIME_IN_DAYS = 0
    MAX_DATA_EXTENSION_TIME_IN_DAYS = 0
    comment = 'This schema is used to test airdna';
"""
create_airdna_monitoring_schema_sql = """
    CREATE TRANSIENT SCHEMA airdna_monitoring
    DATA_RETENTION_TIME_IN_DAYS = 0
    MAX_DATA_EXTENSION_TIME_IN_DAYS = 0
    comment = 'This schema is used to test airdna';
"""
grant_sql = """
    GRANT OWNERSHIP ON DATABASE IDENTIFIER(%(database_name)s)
    TO ROLE IDENTIFIER(%(role_name)s) REVOKE CURRENT GRANTS;
"""

drop_db_sql = "DROP DATABASE IDENTIFIER(%(database_name)s);"
