import os
import pandas as pd
from datetime import datetime
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake

import python.tableau_metadata.tableau_login as login

sonder_snowflake = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
    account=os.environ["SNOWFLAKE_ACCOUNT"],
    role=os.environ["SNOWFLAKE_ACCOUNT"],
    database=os.environ["SNOWFLAKE_ROLE"],
    schema=os.environ["SNOWFLAKE_SCHEMA"],
)
connection_schema = {
    "database": os.environ["SNOWFLAKE_DATABASE"],
    "schema": os.environ["SNOWFLAKE_SCHEMA"],
    "tablename": "customsql_metadata",
}


def get_customsql_metadata(server, object_type="customSQLTables"):
    # Graphql query to get the custom sql metadata
    result = server.metadata.query(
        """
        query listCustomSQLTables {
            customSQLTables {
                id
                name
                query
                downstreamWorkbooks {
                    luid
                    name
                    uri
                }
                downstreamDatasources {
                    luid
                    name
                    uri
                }
            }
        }
        """
    )

    # Display warnings/errors (if any)
    if result.get("errors"):
        logger.info("### Errors/Warnings:")
        logger.info(result["errors"])

    return result["data"][object_type]


def load_data_to_snowflake(metadata):
    # split the result into two dataframes to flatten the nested object
    # downstreamWorkbooks contains the list of tableau workbooks that
    # has the custom sql query embedded in it
    downstreamWorkbook_df = pd.json_normalize(
        data=metadata,
        record_path="downstreamWorkbooks",
        meta=["id", "name", "query"],
        record_prefix="DOWNSTREAMWORKBOOKS_",
    )
    # downstreamDatasources contains the list of tableau workbooks that
    # has the custom sql query embedded in it
    # if the custom sql query has details in both downstream datasource and workbook fields,
    # it means that the workbook is embedded in the datasource
    # and the datasource is referenced in the workbook
    downstreamDatasources_df = pd.json_normalize(
        data=metadata,
        record_path="downstreamDatasources",
        meta=["id", "name", "query"],
        record_prefix="DOWNSTREAMDATASOURCES_",
    )
    merge_df = pd.merge(
        downstreamWorkbook_df, downstreamDatasources_df, how="outer", on=["id", "name", "query"]
    )
    merge_df["upload_datetime_utc"] = datetime.now()
    sonder_snowflake.insert_from_df(
        df=merge_df,
        schema=connection_schema,
        if_exists="replace",
        override_database=True,
    )


def main():
    server = login.set_up_and_log_in()
    load_data_to_snowflake(get_customsql_metadata(server))


if __name__ == "__main__":
    main()
