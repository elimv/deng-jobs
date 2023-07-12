import os
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake


def main():
    prod_repl_db = os.getenv("DATABASE_NAME")
    salesforce_schema = "salesforce"
    tables_to_clean = ["case", "account", "messaging_session"]

    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse="PROD_ETL",
        account="yq44389.us-east-1",
        role="DATA",
        database=prod_repl_db,
        schema=salesforce_schema,
    )

    for table in tables_to_clean:
        delete_query = (
            f"DELETE FROM {prod_repl_db}.{salesforce_schema}.{table} WHERE is_deleted = TRUE"
        )
        logger.info(f"removing deleted rows from salesforce table: {table}")
        sonder_snowflake.execute(delete_query)


if __name__ == "__main__":
    main()
