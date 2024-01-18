import json
import tableauserverclient as TSC
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.logger import logger

sonder_server = "https://10az.online.tableau.com"
site = "sonder"
server_version = "3.5"


def set_up_and_log_in():
    conn = TSC.ConnectionItem()
    conn.token_name, conn.token_value = _get_tableau_auth_secret()
    conn.server = sonder_server
    conn.site = site
    server = _connect_to_server(conn)
    return server


def _get_tableau_auth_secret():
    secrets_manager = SecretsManager()
    secret = json.loads(secrets_manager.get_secret("prod/tableau/pratiksha_pat"))
    token_name = secret.get("personalAccessTokenName")
    token_value = secret.get("personalAccessTokenSecret")
    return token_name, token_value


def _connect_to_server(conn):
    token = conn.token_value

    tableau_auth = TSC.PersonalAccessTokenAuth(
        token_name=conn.token_name, personal_access_token=token, site_id=conn.site
    )
    logger.info(
        "\nSigning in...\nServer: {}\nSite: {}\nToken name: {}".format(
            conn.server, conn.site, conn.token_name
        )
    )

    if not tableau_auth:
        raise TabError("Did not create authentication object. Check arguments.")

    check_ssl_certificate = True
    server = TSC.Server(
        conn.server, use_server_version=True, http_options={"verify": check_ssl_certificate}
    )
    server.auth.sign_in(tableau_auth)
    logger.info("Logged in successfully")
    return server


if __name__ == "__main__":
    set_up_and_log_in()
