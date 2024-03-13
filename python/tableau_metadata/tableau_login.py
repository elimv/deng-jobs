import json
import os
import tableauserverclient as tsc
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.logger import logger


class TableauError(Exception):
    pass


def set_up_and_log_in() -> tsc.Server:
    conn = tsc.ConnectionItem()
    conn.token_name, conn.token_value = _get_tableau_auth_secret()
    conn.server = os.environ["TABLEAU_SONDER_SERVER"]
    conn.site = os.environ["TABLEAU_SITE"]
    server = _connect_to_server(conn)
    return server


def _get_tableau_auth_secret() -> tuple[str, str]:
    secrets_manager = SecretsManager()
    # Todo: Find alternative to using personal access token
    # The personal access token expires after 15 days if not used consecutively
    # else it will expire after a year i.e 1st Feb 2025
    # Anyone with Tableau site admin privileges can create a new token and update the secret.
    secret = json.loads(secrets_manager.get_secret(os.environ["TABLEAU_ACCESS_TOKEN_SECRET_NAME"]))
    token_name = secret[os.environ["TABLEAU_TOKEN_NAME"]]
    token_value = secret[os.environ["TABLEAU_TOKEN_VALUE"]]
    return token_name, token_value


def _connect_to_server(conn: tsc.ConnectionItem) -> tsc.Server:
    tableau_auth = tsc.PersonalAccessTokenAuth(
        token_name=conn.token_name, personal_access_token=conn.token_value, site_id=conn.site
    )
    logger.info(
        "\nSigning in...\nServer: {}\nSite: {}\nToken name: {}".format(
            conn.server, conn.site, conn.token_name
        )
    )
    logger.info("tableau_auth: {}".format(tableau_auth))
    if not tableau_auth:
        raise TableauError("Did not create authentication object. Check arguments.")

    check_ssl_certificate = True
    server = tsc.Server(
        conn.server, use_server_version=True, http_options={"verify": check_ssl_certificate}
    )
    server.auth.sign_in(tableau_auth)
    logger.info("Logged in successfully")
    return server


if __name__ == "__main__":
    set_up_and_log_in()
