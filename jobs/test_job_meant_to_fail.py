tasks:
  run:
    command: '/bin/bash -c "cd asdasdas"'

jobs:
  - job_name: job_meant_to_fail
    execution_order:
      - run
    scheduler_args:
      owner : Data Engineering
      depends_on_past: False
      start_date: '2015-9-1' #Santosh removing this
      email:
        - santosh.nagaral@sonder.com
      email_on_failure: True
      email_on_retry: False
      retries: 1
      scheduler_interval: '10 */13 * * *' 
      catchup: False
      dagrun_timeout: timedelta(minutes=2)
