import os
import pandas as pd
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from typing import Any, Dict

import python.tableau_metadata.tableau_login as login

SCHEMA: dict[str, str] = {
    "database": os.environ["SNOWFLAKE_DATABASE"],
    "schema": os.environ["SNOWFLAKE_SCHEMA"],
    "tablename": "customsql_metadata",
}

ROLE_PRIVILEGES: dict[str, list[str]] = {
    "DENG": ["select"],
    "ANALYTICS": ["select"],
    "DATA": ["all privileges"],
}


class GraphQLQueryError(Exception):
    pass


def _get_customsql_metadata(server: Any) -> Any:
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
    # Display warnings/errors
    if result.get("errors"):
        raise GraphQLQueryError(result["errors"])

    return result["data"]["customSQLTables"]


def _format_graphql_query_reults(metadata: Any) -> pd.DataFrame:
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
    return merge_df


def _load_data_to_snowflake(sonder_snowflake, formated_customsql_result: pd.DataFrame) -> None:
    sonder_snowflake.insert_from_df(
        df=formated_customsql_result,
        schema=SCHEMA,
        if_exists="replace",
        override_database=True,
    )


def _grant_table_permissions_to_roles(
    sonder_snowflake: SonderSnowflake, role_privileges: Dict
) -> None:
    for role, privileges in role_privileges.items():
        for table_privilege in privileges:
            grant_permission = (
                f"Grant {table_privilege} on table "
                f"{SCHEMA['database']}.{SCHEMA['schema']}.{SCHEMA['tablename']}"
                f" to role {role}"
            )
            print(grant_permission)
            sonder_snowflake.execute(grant_permission)


def _get_sonder_snowflake_connection():
    sonder_snowflake = SonderSnowflake(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
    )
    return sonder_snowflake


def main():
    server = login.set_up_and_log_in()
    customsql = _get_customsql_metadata(server)
    # format the result to flatten nested objects
    formated_customsql_result = _format_graphql_query_reults(customsql)
    sonder_snowflake = _get_sonder_snowflake_connection()
    try:
        _load_data_to_snowflake(sonder_snowflake, formated_customsql_result)
        _grant_table_permissions_to_roles(sonder_snowflake, ROLE_PRIVILEGES)
    finally:
        sonder_snowflake.close()


if __name__ == "__main__":
    main()
