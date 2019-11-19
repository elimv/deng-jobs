from databricks_hook import DatabricksHook
import json
import time

def main () :

    dbh = DatabricksHook()
    json_blob = json.loads('{ "job_id": 2888 }')
    run_id = dbh.run_now(json_blob)
    run_state = dbh.get_run_state(run_id)
    while True:
        if run_state.life_cycle_state == 'PENDING' or run_state.life_cycle_state == 'RUNNING':
            print(run_state)
            time.sleep(60)
        else:
            break

        run_state = dbh.get_run_state(run_id)

    print(run_state)

if __name__ == '__main__':
    main()