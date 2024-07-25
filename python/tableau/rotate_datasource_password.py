import json
import os
import tableauserverclient as tsc
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.logger import logger
from typing import Any

import python.tableau.tableau_login as login


def _get_tableau_snowflake_users() -> Any:
    # Get list of snowflake users that need password rotation
    return json.loads(os.environ["SNOWFLAKE_USERS_FOR_TABLEAU"])


def _get_tableau_snowflake_credentials(secret_name) -> Any:
    secret = json.loads(SecretsManager().get_secret(secret_name))
    tableau_username = secret["username"]
    tableau_password = secret["password"]
    return tableau_username, tableau_password


def _update_datasource_passwords(server: Any, tableau_username: str, tableau_password) -> None:
    # Get all published datasources from the server
    all_datasources = tsc.Pager(server.datasources)
    for datasource in all_datasources:
        server.datasources.populate_connections(datasource)
        for connection in datasource.connections:
            if (
                connection.connection_type == "snowflake"
                and connection.username == tableau_username
            ):
                try:
                    connection.password = tableau_password
                    connection.embed_password = True
                    server.datasources.update_connection(datasource, connection)
                    logger.info(f"Updated password for published datasource {datasource.name}")
                except Exception:
                    logger.error(
                        f"Failed to update password for published datasource {datasource.name}"
                    )


def _update_embedded_datasource_passwords(
    server: Any, tableau_username: str, tableau_password
) -> None:
    # Get all workbooks from the server
    all_workbooks = tsc.Pager(server.workbooks)
    for workbook in all_workbooks:
        server.workbooks.populate_connections(workbook)
        for connection in workbook.connections:
            if (
                connection.connection_type.lower() == "snowflake"
                and connection.username.lower() == tableau_username.lower()
            ):
                try:
                    connection.password = tableau_password
                    connection.embed_password = True
                    server.workbooks.update_connection(workbook, connection)
                    logger.info(
                        f"Updated password for embedded datasource {connection.datasource_name}"
                        f"in workbook {workbook.name}"
                    )
                except Exception:
                    logger.error(
                        f"Failed to update password for embedded datasource "
                        f"{connection.datasource_name} in workbook {workbook.name}"
                    )


def main():
    server = login.set_up_and_log_in()
    snowflake_user = _get_tableau_snowflake_users()
    # Get tableau credentials for different snowflake_users from secrets manager
    for user, should_update_password in snowflake_user.items():
        if should_update_password:
            logger.info(f"Rotating credentials for {user}")
            aws_secret_name = "prod/tableau/" + user.lower()
            tableau_username, tableau_password = _get_tableau_snowflake_credentials(aws_secret_name)
            # Loop through all workbooks and data sources to update credntials for tableau_general
            _update_datasource_passwords(server, tableau_username, tableau_password)
            _update_embedded_datasource_passwords(server, tableau_username, tableau_password)
        else:
            logger.info(f"Skipping password rotation for {user}")


if __name__ == "__main__":
    main()
