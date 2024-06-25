# update_tableau_password

## Description
This job is used to update the passwords for the snowflake users listed in the environment variable `SNOWFLAKE_USER_FOR_TABLEAU`. There are currently 3 Snowflake users for tableau. These user credentials are embedded in the datasources allowing tableau to refresh data in the background. 
1.  FPA_TABLEAU_CREATOR
2.  TABLEAU_CREATOR
3.  WORKDAY_READONLY_TABLEAU_CREATOR

Passwords will be updated only for the users whose value is set to `true` in the enable_password_update field in the respective environment.
This will allow us to choose which user to update passwords for in Tableau in each environment.
Passwords for the users need to be first updated in Snowflake and then in the secrets manager.
This job updates passwords for both embedded datasources and published datasources.

## Testing in dev and stage:
Use test dashboards created under the project `Test password update` to test code in dev and stage using the tableau user test_tableau_creator and test_tableau_creator_stage respectively.
https://10az.online.tableau.com/#/site/sonder/projects/635493

NOTE: The format for storing tableau credentials in the secrets manager is as follows-
prod/tableau/<snowflake_username>

Tableau uses personal access tokens for authentication.

Steps to update the tableau authentication token:
1. Create a personal access token by following the steps mentioned in the link below.
    https://help.tableau.com/current/pro/desktop/en-us/useracct.htm#create-a-personal-access-token
2. Copy the token name and the token value as it will be shown once during the creation of the token.
3. Update the token value and name in the secrets manager in the following aws account and name.
    Account: sonder-data (078794231609)
    Name: `prod/ally/tableau_access_token`

## Source
Tableau server client
https://tableau.github.io/server-client-python/docs/


## Target
None


## Idempotency
In the event of failure, this job can be re-run safely.
If the failure is due to the personal access token being expired, anyone with Tableau site admin privileges can create a new access token and update the secret in the secrets manager (see the process above).

## SLA
None
