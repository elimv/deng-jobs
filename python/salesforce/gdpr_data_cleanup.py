import os
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.logger import logger

def main():
    PROD_REPL_DB = os.getenv('PROD_REPL_DB')
    SALESFORCE_SCHEMA = 'salesforce'
    TABLES_TO_DELETE = ['case','account','messaging_session']

    sonder_snowflake = SonderSnowflake(
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            warehouse="PROD_ETL",
            account="yq44389.us-east-1",
            role="DATA",
            database=PROD_REPL_DB,
            schema=SALESFORCE_SCHEMA,
        )

    for table in TABLES_TO_DELETE:
        delete_query = f"DELETE FROM {PROD_REPL_DB}.{SALESFORCE_SCHEMA}.{table} WHERE is_deleted = TRUE"
        logger.info(f"removing deleted rows from salesforce table: {table}") 
        sonder_snowflake.execute(delete_query)

if __name__ == "__main__":
    main()
