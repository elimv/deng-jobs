# snowflake_verify_role_access

## Description
This job performs verification of the Snowflake role hierarchy and access granted/denied.
As such, it doesn't directly process data.

## Source
- Uses the `DATA_PLATFORM_ROLE_VERIFIER` user in Snowflake
- Snowflake password is in `snowflake/data-platform/role-verifier` in sonder-data AWS account
- The rules to be verified are in the `deng-jobs` repo:
  `python/data_governance/verify_role_access/role-rules.yaml`

## Target
No data is processed, so the only output of this job (i.e. "target") is
Airflow logs, and Grafana + Slack for error reporting.

## Idempotency
This job can be safely re-run, it simply checks access for Snowflake roles. 
It doesn't process any data.

## Job Failure
In event of failure, the job can be safely rerun.

The job is configured to have a 4-hour SLA. If the job doesn't run successfully within
a 4-hour interval it will fire a Grafana alert. Individual failed runs will result in
a Slack message being sent to #alerts-data in Slack.
