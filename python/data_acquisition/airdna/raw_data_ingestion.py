import json
import os
import sys
from dengbase.databricks_hook import DatabricksHook
from dengbase.util import Util

LOG = Util.get_logger(__name__)


DATABRICKS_HOST = "default_host = dbc-e73e91a3-52bb.cloud.databricks.com"
DATABRICK_LOGIN = os.environ.get("DATABRICKS_LOGIN")
DATABRICKS_PASSWORD = os.environ.get("DATABRICKS_PASSWORD")
DATABRICKS_TOKEN = os.environ.get("DATABRICKS_TOKEN")


def run_job(job_id):
    dbh = DatabricksHook(
        databricks_host=DATABRICKS_HOST,
        databricks_login=DATABRICK_LOGIN,
        databricks_password=DATABRICKS_PASSWORD,
        databricks_token=DATABRICKS_TOKEN,
    )
    job_str = '{ "job_id": %s }' % str(job_id)
    json_blob = json.loads(job_str)
    run_id = dbh.run_now(json_blob)


if __name__ == "__main__":
    job_id = sys.argv[1]
    print("About to start databricks job_id: {}".format(job_id))
    run_job(job_id)
