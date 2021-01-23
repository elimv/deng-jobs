import json
import os
from dengbase.databricks_hook import DatabricksHook
from dengbase.util import Util

DATABRICKS_HOST = "default_host = dbc-e73e91a3-52bb.cloud.databricks.com"
DATABRICK_LOGIN = os.environ.get("DATABRICKS_LOGIN")
DATABRICKS_PASSWORD = os.environ.get("DATABRICKS_PASSWORD")
DATABRICKS_TOKEN = os.environ.get("DATABRICKS_TOKEN")

LOG = Util.get_logger(__name__)


def main():
    dbh = DatabricksHook(
        databricks_host=DATABRICKS_HOST,
        databricks_login=DATABRICK_LOGIN,
        databricks_password=DATABRICKS_PASSWORD,
        databricks_token=DATABRICKS_TOKEN,
    )
    json_blob = json.loads('{ "job_id": 2888 }')
    run_id = dbh.run_now(json_blob)


if __name__ == "__main__":
    main()
