from databricks_hook import DatabricksHook
import json
import time
from util import Util

LOG = Util.get_logger(__name__)


def _handle_databricks_operator_execution(hook, log, run_id):
    """
    Handles the Airflow + Databricks lifecycle logic for a Databricks operator
    """
    run_page_url = hook.get_run_page_url(run_id)
    log.info('View run status, Spark UI, and logs at %s', run_page_url)
    while True:
        run_state = hook.get_run_state(run_id)
        if run_state.is_terminal:
            if run_state.is_successful:
                log.info('Job is completed successfully.')
                log.info('View run status, Spark UI, and logs at %s',
                         run_page_url)
                return
            else:
                error_message = 'Job failed with terminal state: {s}'.format(
                    s=run_state)
                raise Exception(error_message)
        else:
            log.info('in run state: %s', run_state)
            log.info('View run status, Spark UI, and logs at %s', run_page_url)
            log.info('Sleeping for 60 seconds.')
            time.sleep(60)


def main():

    dbh = DatabricksHook()
    json_blob = json.loads('{ "job_id": 2888 }')
    run_id = dbh.run_now(json_blob)
    run_state = dbh.get_run_state(run_id)
    _handle_databricks_operator_execution(dbh, LOG, run_id)


if __name__ == '__main__':
    main()
