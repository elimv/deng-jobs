import json
import time
from dengbase.databricks_hook import DatabricksHook
from dengbase.util import Util

LOG = Util.get_logger(__name__)


def main():
    dbh = DatabricksHook()
    json_blob = json.loads('{ "job_id": 2888 }')
    run_id = dbh.run_now(json_blob)


if __name__ == "__main__":
    main()
