import json
import sys
from dengbase.databricks_hook import DatabricksHook
from dengbase.util import Util

LOG = Util.get_logger(__name__)


def run_job(job_id):
    dbh = DatabricksHook()
    job_str = '{ "job_id": %s }' % str(job_id)
    json_blob = json.loads(job_str)
    run_id = dbh.run_now(json_blob)


if __name__ == "__main__":
    job_id = sys.argv[1]
    print("About to start databricks job_id: {}".format(job_id))
    run_job(job_id)
